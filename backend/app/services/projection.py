"""Proyección del gasto mensual para los próximos N meses.

El gasto se separa en dos componentes:

* **Frecuente** (gastos marcados como recurrentes): se asume estable y se proyecta con el
  promedio de los últimos 3 meses.
* **Cuotas** de compras en cuotas: ya están cargadas a futuro, así que se suman tal cual y se
  excluyen de la historia que aprende el modelo (para no contarlas dos veces).
* **Variable** (el resto): se proyecta con suavizado exponencial de statsmodels. El modelo
  se elige según cuánta historia haya:
    - 24 meses o más → Holt-Winters con estacionalidad anual.
    - 6 a 23 meses  → Holt con tendencia amortiguada.
    - menos de 6    → promedio de los últimos meses.

Los ingresos se proyectan con el promedio de los últimos 3 meses.
El intervalo (inferior/superior) es aproximado: ±1,96 desvíos de los residuos, creciendo
con la raíz del horizonte.
"""

import math
import warnings
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sqlmodel import Session, select

from app.models import Expense
from app.periods import Month
from app.services.data import first_data_month, load_categories, load_expenses, monthly_frame
from app.services.money import to_base

Z_95 = 1.96
RECENT_MONTHS = 3


@dataclass
class Forecast:
    mean: np.ndarray
    sigma: float
    model: str


def _moving_average(series: pd.Series, horizon: int) -> Forecast:
    recent = series.tail(RECENT_MONTHS)
    sigma = float(series.std(ddof=1)) if len(series) > 1 else 0.0
    return Forecast(np.full(horizon, float(recent.mean())), sigma, "Promedio de los últimos meses")


def forecast_variable(series: pd.Series, horizon: int) -> Forecast:
    """Pronóstico del gasto variable mensual. `series` debe tener índice mensual continuo."""
    if series.empty:
        return Forecast(np.zeros(horizon), 0.0, "Sin datos")
    if len(series) < 6 or float(series.std(ddof=0)) == 0.0:
        return _moving_average(series, horizon)

    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    y = pd.Series(
        series.to_numpy(dtype=float),
        index=pd.date_range(end=pd.Timestamp.today().normalize(), periods=len(series), freq="MS"),
    )
    seasonal = len(series) >= 24
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = ExponentialSmoothing(
                y,
                trend="add",
                damped_trend=True,
                seasonal="add" if seasonal else None,
                seasonal_periods=12 if seasonal else None,
                initialization_method="estimated",
            ).fit()
        mean = np.asarray(model.forecast(horizon), dtype=float)
        residuals = y - model.fittedvalues
        sigma = float(np.nanstd(residuals, ddof=1))
        if not np.all(np.isfinite(mean)):
            raise ValueError("Pronóstico no finito")
    except Exception:
        return _moving_average(series, horizon)

    name = "Holt-Winters (tendencia + estacionalidad anual)" if seasonal else "Holt (tendencia)"
    return Forecast(mean, sigma, name)


def known_installments(session: Session, start: Month, months: int) -> dict[str, float]:
    """Suma de las cuotas ya cargadas en cada mes proyectado (en moneda principal)."""
    rows = session.exec(
        select(Expense.date, Expense.amount, Expense.exchange_rate).where(
            Expense.installment_plan_id.is_not(None),
            Expense.is_recurring == False,  # noqa: E712
            Expense.date >= start.start,
            Expense.date < start.shift(months).start,
        )
    )
    totals: dict[str, float] = {}
    for date, amount, rate in rows:
        key = str(Month.of(date))
        totals[key] = totals.get(key, 0.0) + float(to_base(amount, rate))
    return totals


def project(
    session: Session, months: int, start: Month, history_months: int = 36
) -> dict[str, Any]:
    """Proyecta `months` meses a partir de `start` (incluido) usando la historia previa."""
    last_history = start.shift(-1)
    first = first_data_month(session)
    if first is None or first > last_history:
        history = pd.DataFrame(
            columns=["income", "expense", "recurring", "variable", "installments", "balance"],
            dtype=float,
        )
    else:
        first = max(first, last_history.shift(-(history_months - 1)))
        history = monthly_frame(session, first, last_history)

    variable = forecast_variable(history["variable"] - history["installments"], months)
    installments = known_installments(session, start, months)
    recent = history.tail(RECENT_MONTHS)
    recurring_level = float(recent["recurring"].mean()) if len(recent) else 0.0
    income_level = float(recent["income"].mean()) if len(recent) else 0.0

    forecast = []
    cumulative = 0.0
    for h in range(months):
        period = start.shift(h)
        var_mean = max(float(variable.mean[h]), 0.0)
        fixed = recurring_level + installments.get(str(period), 0.0)
        expense = fixed + var_mean
        margin = Z_95 * variable.sigma * math.sqrt(h + 1)
        balance = income_level - expense
        cumulative += balance
        forecast.append(
            {
                "period": str(period),
                "expense": round(expense, 2),
                "lower": round(max(expense - margin, fixed), 2),
                "upper": round(expense + margin, 2),
                "recurring": round(recurring_level, 2),
                "installments": round(installments.get(str(period), 0.0), 2),
                "variable": round(var_mean, 2),
                "income": round(income_level, 2),
                "balance": round(balance, 2),
                "cumulative_balance": round(cumulative, 2),
            }
        )

    # Estimación mensual por categoría: promedio de los últimos 6 meses de historia.
    by_category = []
    if len(history):
        window_start = Month.parse(history.index[max(len(history) - 6, 0)])
        window = len(history.index[max(len(history) - 6, 0) :])
        expenses = load_expenses(session, window_start.start, last_history.end)
        per_category = expenses.groupby("category_id")["amount"].sum() / window
        for category_id, category in load_categories(session).items():
            avg = float(per_category.get(category_id, 0.0))
            if avg:
                by_category.append(
                    {
                        "category_id": category_id,
                        "name": category.name,
                        "color": category.color,
                        "monthly_average": round(avg, 2),
                        "projected_total": round(avg * months, 2),
                    }
                )
        by_category.sort(key=lambda item: item["monthly_average"], reverse=True)

    total_expense = sum(item["expense"] for item in forecast)
    total_income = sum(item["income"] for item in forecast)
    return {
        "model": variable.model,
        "start": str(start),
        "months": months,
        "history_months_used": len(history),
        "history": [
            {
                "period": period,
                "expense": float(row["expense"]),
                "income": float(row["income"]),
                "recurring": float(row["recurring"]),
                "variable": float(row["variable"]),
                "installments": float(row["installments"]),
            }
            for period, row in history.iterrows()
        ],
        "forecast": forecast,
        "by_category": by_category,
        "summary": {
            "total_expense": round(total_expense, 2),
            "total_income": round(total_income, 2),
            "total_balance": round(total_income - total_expense, 2),
            "average_monthly_expense": round(total_expense / months, 2) if months else 0.0,
            "recurring_monthly": round(recurring_level, 2),
        },
    }
