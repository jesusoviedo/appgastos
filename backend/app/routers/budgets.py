from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.db import get_session
from app.models import Budget, BudgetInput, BudgetRead, Category
from app.routers.common import MonthQuery, parse_month
from app.services.budgets import budget_status

router = APIRouter(prefix="/api/budgets", tags=["Presupuestos"])


@router.get("", response_model=list[BudgetRead])
def list_budgets(session: Session = Depends(get_session)) -> list[Budget]:
    return list(session.exec(select(Budget)))


@router.get("/status")
def get_budget_status(month: MonthQuery, session: Session = Depends(get_session)) -> dict[str, Any]:
    """Gasto del mes frente al límite de cada categoría con presupuesto."""
    return budget_status(session, parse_month(month))


@router.put("/{category_id}", response_model=BudgetRead)
def set_budget(
    category_id: int, data: BudgetInput, session: Session = Depends(get_session)
) -> Budget:
    """Crea o cambia el límite mensual de una categoría."""
    if session.get(Category, category_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoría no encontrada")
    budget = session.exec(select(Budget).where(Budget.category_id == category_id)).first()
    if budget is None:
        budget = Budget(category_id=category_id, amount=data.amount)
    else:
        budget.amount = data.amount
    session.add(budget)
    session.commit()
    session.refresh(budget)
    return budget


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(category_id: int, session: Session = Depends(get_session)) -> None:
    budget = session.exec(select(Budget).where(Budget.category_id == category_id)).first()
    if budget is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esa categoría no tiene presupuesto")
    session.delete(budget)
    session.commit()
