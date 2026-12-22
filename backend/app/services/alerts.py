"""Alertas inteligentes: gastos fuera de lo habitual y riesgo de cerrar el mes en negativo.

Todo se calcula en la moneda principal. Cada alerta lleva sus números en `data` para que el
frontend arme el mensaje con el formato de moneda de la configuración.
"""

import datetime as dt
import statistics
from typing import Any

from sqlmodel import Session, select

from app.config import get_settings
from app.models import Expense
from app.periods import Month
from app.services import projection
from app.services.budgets import budget_status
from app.services.data import load_categories, load_expenses, monthly_frame
from app.services.debts import list_debts
from app.services.goals import list_goals

# Meses anteriores que definen lo "habitual" y mínimo de meses con datos para opinar.
HISTORY_MONTHS = 6
MIN_ACTIVE_MONTHS = 3
# Una categoría es inusual si supera su media por estos desvíos y al menos un 50 %.
SIGMAS = 2.0
MIN_RATIO = 1.5
# Un gasto suelto es inusual si es 3 veces la mediana y supera al mayor de la historia.
SPIKE_FACTOR = 3.0
MIN_EXPENSES_FOR_SPIKE = 5
MAX_SPIKES = 5
# Con gastos estimados por encima de este porcentaje del ingreso se avisa (aunque no sea negativo).
TIGHT_RATIO = 0.9
# Una deuda con vencimiento dentro de estos días ya se avisa.
DEBT_SOON_DAYS = 7

SEVERITY_ORDER = {"danger": 0, "warning": 1, "info": 2}


def _budget_alerts(session: Session, month: Month) -> list[dict[str, Any]]:
    alerts = []
    for item in budget_status(session, month)["items"]:
        if item["level"] == "ok":
            continue
        alerts.append(
            {
                "id": f"budget:{item['category_id']}:{month}:{item['level']}",
                "kind": "budget",
                "severity": "danger" if item["level"] == "over" else "warning",
                "category_id": item["category_id"],
                "category": item["name"],
                "data": {"spent": item["spent"], "limit": item["limit"], "pct": item["pct"]},
            }
        )
    return alerts


def _unusual_categories(session: Session, month: Month) -> list[dict[str, Any]]:
    """Categorías donde lo gastado en el mes supera con holgura lo que suelen costar."""
    window = [month.shift(-n) for n in range(HISTORY_MONTHS, 0, -1)]
    expenses = load_expenses(session, window[0].start, month.end)
    # Las cuotas ya estaban previstas: no son una sorpresa.
    expenses = expenses[~expenses["is_installment"]]
    if expenses.empty:
        return []
    table = expenses.pivot_table(
        index="category_id", columns="period", values="amount", aggfunc="sum", fill_value=0.0
    )
    categories = load_categories(session)
    alerts = []
    for category_id, row in table.iterrows():
        history = [float(row.get(str(m), 0.0)) for m in window]
        current = float(row.get(str(month), 0.0))
        if sum(1 for v in history if v > 0) < MIN_ACTIVE_MONTHS:
            continue
        mean = statistics.fmean(history)
        spread = max(statistics.stdev(history), 0.1 * mean)
        if mean <= 0 or current < MIN_RATIO * mean or current <= mean + SIGMAS * spread:
            continue
        category = categories.get(int(category_id))
        alerts.append(
            {
                "id": f"unusual-category:{category_id}:{month}",
                "kind": "unusual_category",
                "severity": "warning",
                "category_id": int(category_id),
                "category": category.name if category else "",
                "data": {
                    "spent": round(current, 2),
                    "typical": round(mean, 2),
                    "pct_over": round((current / mean - 1) * 100, 1),
                },
            }
        )
    alerts.sort(key=lambda a: a["data"]["pct_over"], reverse=True)
    return alerts


def _unusual_expenses(session: Session, month: Month) -> list[dict[str, Any]]:
    """Gastos sueltos del mes mucho mayores que cualquier otro de su categoría."""
    start = month.shift(-HISTORY_MONTHS).start
    rows = session.exec(
        select(Expense).where(
            Expense.date >= start,
            Expense.date < month.end,
            Expense.is_recurring == False,  # noqa: E712
            Expense.installment_plan_id == None,  # noqa: E711
        )
    ).all()
    by_category: dict[int, list[Expense]] = {}
    for expense in rows:
        by_category.setdefault(expense.category_id, []).append(expense)
    categories = load_categories(session)

    def base(expense: Expense) -> float:
        return float(expense.amount) * float(expense.exchange_rate or 1)

    alerts = []
    for category_id, items in by_category.items():
        past = [base(e) for e in items if e.date < month.start]
        if len(past) < MIN_EXPENSES_FOR_SPIKE:
            continue
        median, highest = statistics.median(past), max(past)
        for expense in items:
            amount = base(expense)
            if expense.date < month.start or amount < SPIKE_FACTOR * median or amount <= highest:
                continue
            category = categories.get(category_id)
            alerts.append(
                {
                    "id": f"unusual-expense:{expense.id}",
                    "kind": "unusual_expense",
                    "severity": "warning",
                    "category_id": category_id,
                    "category": category.name if category else "",
                    "data": {
                        "description": expense.description,
                        "date": expense.date.isoformat(),
                        "amount": round(amount, 2),
                        "typical": round(median, 2),
                    },
                }
            )
    alerts.sort(key=lambda a: a["data"]["amount"] / max(a["data"]["typical"], 1), reverse=True)
    return alerts[:MAX_SPIKES]


def _projection_alert(session: Session, month: Month) -> list[dict[str, Any]]:
    """Avisa si, según la proyección, el mes cierra en negativo o con muy poco margen."""
    forecast = projection.project(session, 1, month)
    if forecast["model"] == "Sin datos":
        return []
    point = forecast["forecast"][0]
    so_far = monthly_frame(session, month, month).iloc[0]
    # Lo ya gastado o cobrado no puede quedar por debajo de lo estimado para todo el mes.
    expected_expense = max(point["expense"], float(so_far["expense"]))
    expected_income = max(point["income"], float(so_far["income"]))
    if expected_income <= 0:
        return []
    balance = expected_income - expected_expense
    if balance >= 0 and expected_expense <= TIGHT_RATIO * expected_income:
        return []
    return [
        {
            "id": f"projection:{month}:{'negative' if balance < 0 else 'tight'}",
            "kind": "projection",
            "severity": "danger" if balance < 0 else "warning",
            "category_id": None,
            "category": "",
            "data": {
                "expected_expense": round(expected_expense, 2),
                "expected_income": round(expected_income, 2),
                "expected_balance": round(balance, 2),
                "spent": round(float(so_far["expense"]), 2),
                "income_so_far": round(float(so_far["income"]), 2),
            },
        }
    ]


def _debt_alerts(session: Session, today: dt.date) -> list[dict[str, Any]]:
    """Deudas y préstamos vencidos o por vencer en los próximos días."""
    alerts = []
    for debt in list_debts(session, today):
        days = debt.days_to_due
        if debt.status == "paid" or days is None or days > DEBT_SOON_DAYS:
            continue
        overdue = debt.status == "overdue"
        alerts.append(
            {
                "id": f"debt:{debt.id}:{'overdue' if overdue else 'soon'}:{debt.due_date}",
                "kind": "debt",
                "severity": "danger" if overdue and debt.kind == "owe" else "warning",
                "category_id": None,
                "category": "",
                "data": {
                    "person": debt.person,
                    "direction": debt.kind,
                    "pending": float(debt.pending),
                    "due_date": str(debt.due_date),
                    "days": days,
                },
            }
        )
    return alerts


def _goal_alerts(session: Session, today: dt.date) -> list[dict[str, Any]]:
    """Metas de ahorro cuya fecha ya pasó sin llegar al monto."""
    return [
        {
            "id": f"goal:{goal.id}:late:{goal.target_date}",
            "kind": "goal",
            "severity": "warning",
            "category_id": None,
            "category": "",
            "data": {
                "name": goal.name,
                "target_date": str(goal.target_date),
                "remaining": float(goal.remaining),
                "percent": goal.percent,
            },
        }
        for goal in list_goals(session, today)
        if goal.status == "late"
    ]


def build_alerts(
    session: Session, month: Month, today: dt.date | None = None
) -> list[dict[str, Any]]:
    """Alertas del mes, de la más grave a la menos. La proyección solo aplica al mes actual o
    al siguiente: más lejos no tiene sentido hablar de "a este ritmo"."""
    today = today or get_settings().today()
    alerts: list[dict[str, Any]] = []
    if Month.of(today) <= month <= Month.of(today).shift(1):
        alerts += _projection_alert(session, month)
    if Month.of(today) == month:
        # Dependen de «hoy», no del mes que se mira: solo se muestran en el mes en curso.
        alerts += _debt_alerts(session, today)
        alerts += _goal_alerts(session, today)
    alerts += _budget_alerts(session, month)
    alerts += _unusual_categories(session, month)
    alerts += _unusual_expenses(session, month)
    alerts.sort(key=lambda a: SEVERITY_ORDER[a["severity"]])
    return alerts
