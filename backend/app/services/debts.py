"""Saldo pendiente de las deudas y préstamos."""

import datetime as dt
from decimal import Decimal

from sqlalchemy import func
from sqlmodel import Session, select

from app.models import Debt, DebtPayment, DebtRead

ZERO = Decimal(0)


def debt_progress(debt: Debt, paid: Decimal, today: dt.date) -> DebtRead:
    pending = max(debt.amount - paid, ZERO)
    days_to_due = (debt.due_date - today).days if debt.due_date else None
    if pending == 0:
        status = "paid"
    elif days_to_due is not None and days_to_due < 0:
        status = "overdue"
    else:
        status = "open"
    return DebtRead.model_validate(
        debt,
        update={
            "paid": paid,
            "pending": pending,
            "status": status,
            "days_to_due": days_to_due if status != "paid" else None,
        },
    )


def paid_by_debt(session: Session) -> dict[int, Decimal]:
    rows = session.exec(
        select(DebtPayment.debt_id, func.sum(DebtPayment.amount)).group_by(DebtPayment.debt_id)
    ).all()
    return {debt_id: Decimal(str(total or 0)) for debt_id, total in rows}


def list_debts(session: Session, today: dt.date) -> list[DebtRead]:
    paid = paid_by_debt(session)
    debts = session.exec(select(Debt).order_by(Debt.id)).all()
    return [debt_progress(debt, paid.get(debt.id, ZERO), today) for debt in debts]
