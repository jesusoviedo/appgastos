from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.db import get_session
from app.models import Category, CategoryCreate, CategoryRead, CategoryUpdate, Expense

router = APIRouter(prefix="/api/categories", tags=["Categorías"])


def _get_or_404(session: Session, category_id: int) -> Category:
    category = session.get(Category, category_id)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoría no encontrada")
    return category


def _commit(session: Session) -> None:
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ya existe una categoría con ese nombre"
        ) from exc


@router.get("", response_model=list[CategoryRead])
def list_categories(session: Session = Depends(get_session)) -> list[Category]:
    return list(session.exec(select(Category).order_by(Category.name)))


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
def delete_category(category_id: int, session: Session = Depends(get_session)) -> None:
    category = _get_or_404(session, category_id)
    in_use = session.exec(
        select(func.count()).select_from(Expense).where(Expense.category_id == category_id)
    ).one()
    if in_use:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"La categoría tiene {in_use} gasto(s). Reasigná o eliminá esos gastos primero.",
        )
    session.delete(category)
    session.commit()
