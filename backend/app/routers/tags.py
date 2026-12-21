import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.db import get_session
from app.models import Category, Expense, ExpenseTag, Tag, TagRead
from app.services.money import base_amount
from app.services.tags import normalize_tag_name

router = APIRouter(prefix="/api/tags", tags=["Etiquetas"])


class TagSummary(TagRead):
    expense_count: int = 0
    total: float = 0.0
    first_date: dt.date | None = None
    last_date: dt.date | None = None


class TagCategoryTotal(BaseModel):
    category_id: int
    name: str
    color: str
    count: int
    total: float


class TagDetail(TagSummary):
    by_category: list[TagCategoryTotal] = Field(default_factory=list)
    by_month: dict[str, float] = Field(default_factory=dict)


class TagUpdate(BaseModel):
    name: str


def _get_or_404(session: Session, tag_id: int) -> Tag:
    tag = session.get(Tag, tag_id)
    if tag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Etiqueta no encontrada")
    return tag


def _summaries(session: Session, tag_id: int | None = None) -> list[TagSummary]:
    totals = (
        select(
            ExpenseTag.tag_id,
            func.count(),
            func.sum(base_amount(Expense)),
            func.min(Expense.date),
            func.max(Expense.date),
        )
        .join(Expense, col(Expense.id) == ExpenseTag.expense_id)
        .group_by(ExpenseTag.tag_id)
    )
    stats = {row[0]: row for row in session.exec(totals)}
    query = select(Tag).order_by(Tag.name)
    if tag_id is not None:
        query = query.where(Tag.id == tag_id)
    result = []
    for tag in session.exec(query):
        _, count, total, first, last = stats.get(tag.id, (tag.id, 0, 0, None, None))
        first_date = dt.date.fromisoformat(first) if isinstance(first, str) else first
        last_date = dt.date.fromisoformat(last) if isinstance(last, str) else last
        result.append(
            TagSummary(
                id=tag.id,
                name=tag.name,
                expense_count=count,
                total=round(float(total or 0), 2),
                first_date=first_date,
                last_date=last_date,
            )
        )
    return result


@router.get("", response_model=list[TagSummary])
def list_tags(session: Session = Depends(get_session)) -> list[TagSummary]:
    """Etiquetas con la cantidad de gastos y el total gastado (en moneda principal)."""
    return _summaries(session)


@router.get("/{tag_id}", response_model=TagDetail)
def get_tag(tag_id: int, session: Session = Depends(get_session)) -> TagDetail:
    """Detalle de una etiqueta: total por categoría y por mes."""
    _get_or_404(session, tag_id)
    summary = _summaries(session, tag_id)[0]
    rows = session.exec(
        select(Expense.category_id, Expense.date, base_amount(Expense))
        .join(ExpenseTag, col(Expense.id) == ExpenseTag.expense_id)
        .where(ExpenseTag.tag_id == tag_id)
    ).all()
    categories = {c.id: c for c in session.exec(select(Category))}
    by_category: dict[int, TagCategoryTotal] = {}
    by_month: dict[str, float] = {}
    for category_id, date, amount in rows:
        category = categories[category_id]
        entry = by_category.setdefault(
            category_id,
            TagCategoryTotal(
                category_id=category_id, name=category.name, color=category.color, count=0, total=0
            ),
        )
        entry.count += 1
        entry.total = round(entry.total + float(amount), 2)
        key = f"{date.year:04d}-{date.month:02d}"
        by_month[key] = round(by_month.get(key, 0.0) + float(amount), 2)
    return TagDetail(
        **summary.model_dump(),
        by_category=sorted(by_category.values(), key=lambda c: c.total, reverse=True),
        by_month=dict(sorted(by_month.items())),
    )


@router.patch("/{tag_id}", response_model=TagRead)
def rename_tag(tag_id: int, data: TagUpdate, session: Session = Depends(get_session)) -> Tag:
    tag = _get_or_404(session, tag_id)
    name = normalize_tag_name(data.name)
    if not name:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "El nombre no puede estar vacío")
    tag.name = name
    session.add(tag)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ya existe una etiqueta con ese nombre"
        ) from exc
    session.refresh(tag)
    return tag


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(tag_id: int, session: Session = Depends(get_session)) -> None:
    """Elimina la etiqueta; los gastos que la tenían se conservan."""
    session.delete(_get_or_404(session, tag_id))
    session.commit()
