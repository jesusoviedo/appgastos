"""Saldos de las cuentas, en la moneda principal."""

from decimal import Decimal
from typing import Any

from sqlalchemy import func
from sqlmodel import Session, select

from app.models import Account, Expense, Income, InstallmentPlan, Transfer
from app.services.money import base_amount


def _dec(value: Any) -> Decimal:
    return Decimal(str(value or 0))


def account_balances(session: Session) -> dict[int, Decimal]:
    """Saldo inicial + ingresos - gastos + transferencias recibidas - transferencias enviadas."""
    incomes = dict(
        session.exec(
            select(Income.account_id, func.sum(base_amount(Income)))
            .where(Income.account_id.is_not(None))
            .group_by(Income.account_id)
        ).all()
    )
    expenses = dict(
        session.exec(
            select(Expense.account_id, func.sum(base_amount(Expense)))
            .where(Expense.account_id.is_not(None))
            .group_by(Expense.account_id)
        ).all()
    )
    received = dict(
        session.exec(
            select(Transfer.to_account_id, func.sum(Transfer.amount)).group_by(
                Transfer.to_account_id
            )
        ).all()
    )
    sent = dict(
        session.exec(
            select(Transfer.from_account_id, func.sum(Transfer.amount)).group_by(
                Transfer.from_account_id
            )
        ).all()
    )
    balances: dict[int, Decimal] = {}
    for account in session.exec(select(Account)):
        key = account.id
        balances[key] = (
            _dec(account.initial_balance)
            + _dec(incomes.get(key))
            - _dec(expenses.get(key))
            + _dec(received.get(key))
            - _dec(sent.get(key))
        ).quantize(Decimal("0.01"))
    return balances


def account_usage(session: Session) -> dict[int, int]:
    """Cuántos gastos, ingresos, compras en cuotas y transferencias usan cada cuenta."""
    usage: dict[int, int] = {}
    for column in (
        Expense.account_id,
        Income.account_id,
        InstallmentPlan.account_id,
        Transfer.from_account_id,
        Transfer.to_account_id,
    ):
        for account_id, count in session.exec(
            select(column, func.count()).where(column.is_not(None)).group_by(column)
        ):
            usage[account_id] = usage.get(account_id, 0) + count
    return usage
