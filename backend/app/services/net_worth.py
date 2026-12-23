"""Patrimonio neto: cuánto tenés en total y cómo fue cambiando mes a mes (en moneda principal).

Patrimonio = saldos iniciales de las cuentas + ingresos - gastos (con fecha hasta el corte) - cuotas
que todavía no vencieron. Las cuotas se restan enteras al comprar: es plata que ya debés.

Las metas y las deudas se informan aparte y no se suman: sus aportes, préstamos y pagos no se
cargan como ingresos ni gastos, así que sumarlos contaría la misma plata dos veces.
"""

import datetime as dt
from decimal import Decimal
from typing import Any

from sqlalchemy import func
from sqlmodel import Session, select

from app.models import Account, Expense, InstallmentPlan
from app.periods import Month, month_range
from app.services import projection
from app.services.data import first_data_month, load_expenses, load_incomes
from app.services.debts import list_debts
from app.services.goals import saved_by_goal

PROJECTION_MONTHS = 6


def _money(value: float | Decimal) -> float:
    return round(float(value), 2)


def _cutoff(month: Month, today: dt.date) -> dt.date:
    """Último día que cuenta para el mes: el fin de mes, u hoy si es el mes en curso."""
    last_day = month.end - dt.timedelta(days=1)
    return min(last_day, today)


class _Ledger:
    """Movimientos cargados una sola vez para calcular el patrimonio en cualquier fecha."""

    def __init__(self, session: Session, first: Month, today: dt.date) -> None:
        last_expense = session.exec(select(func.max(Expense.date))).one()
        end = max(today, last_expense or today) + dt.timedelta(days=1)
        self.expenses = load_expenses(session, first.start, end)
        self.incomes = load_incomes(session, first.start, end)
        installments = self.expenses[self.expenses["plan_id"].notna()].copy()
        # Una cuota cuenta como deuda solo desde la compra (fecha de inicio del plan).
        starts = dict(session.exec(select(InstallmentPlan.id, InstallmentPlan.start_date)).all())
        installments["bought"] = [
            starts.get(int(plan), d)
            for plan, d in zip(installments["plan_id"], installments["date"], strict=True)
        ]
        self.installments = installments

    def savings(self, cutoff: dt.date) -> float:
        income = self.incomes.loc[self.incomes["date"] <= cutoff, "amount"].sum()
        expense = self.expenses.loc[self.expenses["date"] <= cutoff, "amount"].sum()
        return float(income - expense)

    def pending_installments(self, cutoff: dt.date) -> float:
        rows = self.installments
        pending = (rows["date"] > cutoff) & (rows["bought"] <= cutoff)
        return float(rows.loc[pending, "amount"].sum())


def net_worth_report(session: Session, today: dt.date, months: int = 24) -> dict[str, Any]:
    initial = float(
        sum((a.initial_balance for a in session.exec(select(Account))), start=Decimal(0))
    )
    has_accounts = session.exec(select(func.count()).select_from(Account)).one() > 0
    current = Month.of(today)
    first = first_data_month(session)
    if first is not None and first > current:
        first = None
    ledger = _Ledger(session, first, today) if first is not None else None
    savings = ledger.savings(today) if ledger else 0.0
    pending = ledger.pending_installments(today) if ledger else 0.0
    net_worth = initial + savings - pending

    history: list[dict[str, Any]] = []
    if ledger is not None and first is not None:
        previous = initial
        for month in month_range(first, current):
            cutoff = _cutoff(month, today)
            value = initial + ledger.savings(cutoff) - ledger.pending_installments(cutoff)
            history.append(
                {
                    "period": str(month),
                    "net_worth": _money(value),
                    "change": _money(value - previous),
                }
            )
            previous = value
    history = history[-months:]

    forecast: list[dict[str, Any]] = []
    if first is not None:
        result = projection.project(session, PROJECTION_MONTHS, current.shift(1))
        if result["model"] != "Sin datos":
            running = net_worth
            for point in result["forecast"]:
                # Las cuotas futuras ya están restadas en el patrimonio de hoy.
                running += point["balance"] + point["installments"]
                forecast.append({"period": point["period"], "net_worth": _money(running)})

    debts = list_debts(session, today)
    owe = sum((d.pending for d in debts if d.kind == "owe"), start=Decimal(0))
    owed = sum((d.pending for d in debts if d.kind == "owed"), start=Decimal(0))
    goals = sum((max(v, Decimal(0)) for v in saved_by_goal(session).values()), start=Decimal(0))

    return {
        "as_of": today.isoformat(),
        "first_period": str(first) if first else None,
        "has_accounts": has_accounts,
        "current": {
            "net_worth": _money(net_worth),
            "initial_balances": _money(initial),
            "accumulated_savings": _money(savings),
            "pending_installments": _money(pending),
            "goals_saved": _money(goals),
            "debts_owe": _money(owe),
            "debts_owed": _money(owed),
        },
        "history": history,
        "projection": forecast,
    }
