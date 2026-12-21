from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, update
from sqlmodel import Session, select

from app.db import get_session
from app.models import (
    Category,
    CategoryCreate,
    CategoryRead,
    CategoryUpdate,
    CategoryWithUsage,
    Expense,
)
from app.routers.common import commit_category as _commit

router = APIRouter(prefix="/api/categories", tags=["Categorías"])


def _get_or_404(session: Session, category_id: int) -> Category:
    category = session.get(Category, category_id)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoría no encontrada")
    return category


@router.get("", response_model=list[CategoryWithUsage])
def list_categories(session: Session = Depends(get_session)) -> list[CategoryWithUsage]:
    """Categorías con la cantidad de gastos de cada una."""
    counts = dict(
        session.exec(select(Expense.category_id, func.count()).group_by(Expense.category_id)).all()
    )
    return [
        CategoryWithUsage.model_validate(c, update={"usage_count": counts.get(c.id, 0)})
        for c in session.exec(select(Category).order_by(Category.name))
    ]


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(data: CategoryCreate, session: Session = Depends(get_session)) -> Category:
    category = Category.model_validate(data)
    session.add(category)
    _commit(session)
    session.refresh(category)
    return category


@router.patch("/{category_id}", response_model=CategoryRead)
def update_category(
    category_id: int, data: CategoryUpdate, session: Session = Depends(get_session)
) -> Category:
    category = _get_or_404(session, category_id)
    category.sqlmodel_update(data.model_dump(exclude_unset=True))
    session.add(category)
    _commit(session)
    session.refresh(category)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: int,
    reassign_to: int | None = None,
    session: Session = Depends(get_session),
) -> None:
    """Elimina la categoría. Si tiene gastos, `reassign_to` indica a cuál moverlos."""
    category = _get_or_404(session, category_id)
    in_use = session.exec(
        select(func.count()).select_from(Expense).where(Expense.category_id == category_id)
    ).one()
    if in_use:
        if reassign_to is None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"La categoría tiene {in_use} gasto(s). Elegí otra categoría para moverlos.",
            )
        if reassign_to == category_id or session.get(Category, reassign_to) is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "La categoría de destino no es válida"
            )
        session.exec(
            update(Expense)
            .where(Expense.category_id == category_id)
            .values(category_id=reassign_to)
        )
    session.delete(category)
    session.commit()
