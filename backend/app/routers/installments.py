import datetime as dt
from decimal import ROUND_DOWN, Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete
from sqlalchemy.orm import selectinload
from sqlmodel import Session, col, select

from app.config import get_settings
from app.db import get_session
from app.models import (
    Account,
    Category,
    Expense,
    ExpenseRead,
    InstallmentPlan,
    InstallmentPlanCreate,
    InstallmentPlanRead,
)
from app.periods import Month, same_day_in_month
from app.services.money import normalize_currency
from app.services.tags import resolve_tags

router = APIRouter(prefix="/api/installments", tags=["Cuotas"])


def _get_or_404(session: Session, plan_id: int) -> InstallmentPlan:
    plan = session.get(InstallmentPlan, plan_id)
    if plan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compra en cuotas no encontrada")
    return plan


def _installments(session: Session, plan_id: int) -> list[Expense]:
    return list(
        session.exec(
            select(Expense)
            .options(selectinload(Expense.tags))  # type: ignore[arg-type]
            .where(Expense.installment_plan_id == plan_id)
            .order_by(col(Expense.installment_number))
        )
    )


def _read(
    plan: InstallmentPlan, installments: list[Expense], with_items: bool
) -> InstallmentPlanRead:
    today = dt.date.today()
    pending = [e for e in installments if e.date > today]
    return InstallmentPlanRead.model_validate(
        plan,
        update={
            "paid": len(installments) - len(pending),
            "next_date": pending[0].date if pending else None,
            "remaining_amount": sum((e.amount for e in pending), Decimal(0)),
            "installments": [ExpenseRead.model_validate(e) for e in installments]
            if with_items
            else [],
        },
    )


def split_amount(total: Decimal, count: int, decimals: int) -> list[Decimal]:
    """Reparte `total` en `count` cuotas iguales; la última absorbe el resto del redondeo."""
    step = Decimal(1).scaleb(-decimals)
    each = (total / count).quantize(step, rounding=ROUND_DOWN)
    return [each] * (count - 1) + [total - each * (count - 1)]


@router.get("", response_model=list[InstallmentPlanRead])
def list_plans(session: Session = Depends(get_session)) -> list[InstallmentPlanRead]:
    """Compras en cuotas (las más nuevas primero), con el avance de cada una."""
    plans = session.exec(
        select(InstallmentPlan).order_by(
            col(InstallmentPlan.start_date).desc(), col(InstallmentPlan.id).desc()
        )
    ).all()
    return [_read(p, _installments(session, p.id), with_items=False) for p in plans]


@router.get("/{plan_id}", response_model=InstallmentPlanRead)
def get_plan(plan_id: int, session: Session = Depends(get_session)) -> InstallmentPlanRead:
    plan = _get_or_404(session, plan_id)
    return _read(plan, _installments(session, plan.id), with_items=True)


@router.post("", response_model=InstallmentPlanRead, status_code=status.HTTP_201_CREATED)
def create_plan(
    data: InstallmentPlanCreate, session: Session = Depends(get_session)
) -> InstallmentPlanRead:
    """Registra la compra y genera un gasto por cada cuota, una por mes desde `start_date`."""
    if session.get(Category, data.category_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La categoría no existe")
    if data.account_id is not None and session.get(Account, data.account_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La cuenta no existe")
    currency, rate = normalize_currency(data.currency, data.exchange_rate)
    decimals = 2 if currency else get_settings().currency_decimals
    amounts = split_amount(data.total_amount, data.count, decimals)
    if amounts[0] <= 0:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "El monto es muy chico para ese número de cuotas"
        )

    plan = InstallmentPlan(
        description=data.description.strip(),
        total_amount=data.total_amount,
        count=data.count,
        start_date=data.start_date,
        category_id=data.category_id,
        account_id=data.account_id,
        currency=currency,
        exchange_rate=rate,
    )
    session.add(plan)
    session.flush()
    first = Month.of(data.start_date)
    tags = resolve_tags(session, data.tags)
    for number, amount in enumerate(amounts, start=1):
        expense = Expense(
            amount=amount,
            date=same_day_in_month(data.start_date, first.shift(number - 1)),
            description=f"{plan.description} (cuota {number}/{data.count})",
            category_id=data.category_id,
            is_recurring=False,
            account_id=data.account_id,
            currency=currency,
            exchange_rate=rate,
            installment_plan_id=plan.id,
            installment_number=number,
        )
        expense.tags = list(tags)
        session.add(expense)
    session.commit()
    session.refresh(plan)
    return _read(plan, _installments(session, plan.id), with_items=True)


@router.delete("/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(
    plan_id: int,
    scope: Literal["all", "pending"] = "all",
    session: Session = Depends(get_session),
) -> None:
    """Elimina la compra con todas sus cuotas (`all`) o solo las que todavía no vencieron
    (`pending`), conservando lo ya pagado."""
    plan = _get_or_404(session, plan_id)
    installments = _installments(session, plan.id)
    doomed = (
        installments if scope == "all" else [e for e in installments if e.date > dt.date.today()]
    )
    for expense in doomed:
        session.delete(expense)
    session.flush()
    if len(doomed) == len(installments):
        session.exec(delete(InstallmentPlan).where(InstallmentPlan.id == plan.id))
    session.commit()
