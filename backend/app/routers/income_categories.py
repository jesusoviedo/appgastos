from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, update
from sqlmodel import Session, select

from app.db import get_session
from app.models import (
    CategoryCreate,
    CategoryRead,
    CategoryUpdate,
    CategoryWithUsage,
    Income,
    IncomeCategory,
)
from app.routers.common import commit_category

router = APIRouter(prefix="/api/income-categories", tags=["Categorías de ingresos"])


def _get_or_404(session: Session, category_id: int) -> IncomeCategory:
    category = session.get(IncomeCategory, category_id)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoría no encontrada")
    return category


@router.get("", response_model=list[CategoryWithUsage])
def list_income_categories(session: Session = Depends(get_session)) -> list[CategoryWithUsage]:
    """Categorías de ingresos con la cantidad de ingresos de cada una."""
    counts = dict(
        session.exec(select(Income.category_id, func.count()).group_by(Income.category_id)).all()
    )
    return [
        CategoryWithUsage.model_validate(c, update={"usage_count": counts.get(c.id, 0)})
        for c in session.exec(select(IncomeCategory).order_by(IncomeCategory.name))
    ]


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_income_category(
    data: CategoryCreate, session: Session = Depends(get_session)
) -> IncomeCategory:
    category = IncomeCategory.model_validate(data)
    session.add(category)
    commit_category(session)
    session.refresh(category)
    return category


@router.patch("/{category_id}", response_model=CategoryRead)
def update_income_category(
    category_id: int, data: CategoryUpdate, session: Session = Depends(get_session)
) -> IncomeCategory:
    category = _get_or_404(session, category_id)
    category.sqlmodel_update(data.model_dump(exclude_unset=True))
    session.add(category)
    commit_category(session)
    session.refresh(category)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_income_category(
    category_id: int,
    reassign_to: int | None = None,
    clear: bool = False,
    session: Session = Depends(get_session),
) -> None:
    """Elimina la categoría. Si tiene ingresos, `reassign_to` los mueve a otra categoría y
    `clear=true` los deja sin categoría."""
    category = _get_or_404(session, category_id)
    in_use = session.exec(
        select(func.count()).select_from(Income).where(Income.category_id == category_id)
    ).one()
    if in_use:
        if reassign_to is None and not clear:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"La categoría tiene {in_use} ingreso(s). "
                "Elegí otra categoría o dejalos sin categoría.",
            )
        if reassign_to is not None and (
            clear or reassign_to == category_id or session.get(IncomeCategory, reassign_to) is None
        ):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "La categoría de destino no es válida"
            )
        session.exec(
            update(Income).where(Income.category_id == category_id).values(category_id=reassign_to)
        )
    session.delete(category)
    session.commit()
