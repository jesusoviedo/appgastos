"""Reportes mensuales, anuales y comparaciones entre periodos."""

from typing import Any

import pandas as pd
from sqlmodel import Session

from app.periods import Month, month_range
from app.services.data import load_categories, load_expenses, monthly_frame


def pct_change(current: float, base: float) -> float | None:
    """Variación porcentual; None cuando la base es cero (no hay contra qué comparar)."""
    if base == 0:
        return None
    return round((current - base) / abs(base) * 100, 2)


def _totals(row: pd.Series) -> dict[str, float | None]:
    income = float(row["income"])
    expense = float(row["expense"])
    return {
        "income": income,
        "expense": expense,
        "balance": income - expense,
        "recurring_expense": float(row["recurring"]),
        "variable_expense": float(row["variable"]),
        "savings_rate": round((income - expense) / income * 100, 2) if income else None,
    }


def _comparison(current: dict[str, Any], base: dict[str, Any], period: str) -> dict[str, Any]:
    keys = ("income", "expense", "balance")
    return {
        "period": period,
        "totals": base,
        "delta": {k: current[k] - base[k] for k in keys},
        "delta_pct": {k: pct_change(current[k], base[k]) for k in keys},
    }


def _by_category(session: Session, months: dict[str, Month]) -> list[dict[str, Any]]:
    """Gasto por categoría para varios periodos (clave → mes)."""
    categories = load_categories(session)
    amounts: dict[str, pd.Series] = {}
    for key, month in months.items():
        df = load_expenses(session, month.start, month.end)
        amounts[key] = df.groupby("category_id")["amount"].sum()

    current_total = float(amounts["current"].sum())
    result = []
    for category_id, category in categories.items():
        values = {key: float(series.get(category_id, 0.0)) for key, series in amounts.items()}
        if not any(values.values()):
            continue
        result.append(
            {
                "category_id": category_id,
                "name": category.name,
                "color": category.color,
                **values,
                "share": round(values["current"] / current_total * 100, 2) if current_total else 0,
                "delta_pct_previous": pct_change(values["current"], values.get("previous", 0.0)),
                "delta_pct_last_year": pct_change(
                    values["current"], values.get("same_month_last_year", 0.0)
                ),
            }
        )
    result.sort(key=lambda item: item["current"], reverse=True)
    return result


def monthly_report(session: Session, month: Month) -> dict[str, Any]:
    previous = month.shift(-1)
    last_year = month.shift(-12)
    frame = monthly_frame(session, last_year, month)

    current = _totals(frame.loc[str(month)])
    previous_totals = _totals(frame.loc[str(previous)])
    last_year_totals = _totals(frame.loc[str(last_year)])

    return {
        "period": str(month),
        "totals": current,
        "comparisons": {
            "previous": _comparison(current, previous_totals, str(previous)),
            "same_month_last_year": _comparison(current, last_year_totals, str(last_year)),
        },
        "by_category": _by_category(
            session,
            {"current": month, "previous": previous, "same_month_last_year": last_year},
        ),
    }


def trend(session: Session, last: Month, months: int) -> list[dict[str, Any]]:
    """Serie mensual de los últimos `months` meses hasta `last` (incluido)."""
    first = last.shift(-(months - 1))
    frame = monthly_frame(session, first, last)
    return [{"period": period, **_totals(row)} for period, row in frame.iterrows()]


def yearly_report(session: Session, year: int) -> dict[str, Any]:
    first = Month(year, 1)
    last = Month(year, 12)
    frame = monthly_frame(session, first.shift(-12), last)
    current_year = frame.loc[[str(m) for m in month_range(first, last)]]
    previous_year = frame.loc[[str(m) for m in month_range(first.shift(-12), last.shift(-12))]]

    totals = _totals(current_year.sum())
    previous_totals = _totals(previous_year.sum())

    # Gasto mensual por categoría (para el gráfico apilado) y total anual vs. año anterior.
    categories = load_categories(session)
    expenses = load_expenses(session, first.shift(-12).start, last.end)
    expenses["year"] = [d.year for d in expenses["date"]]
    periods = list(current_year.index)
    by_category = []
    for category_id, category in categories.items():
        cat = expenses[expenses["category_id"] == category_id]
        this_year = cat[cat["year"] == year]
        prev_year_total = float(cat[cat["year"] == year - 1]["amount"].sum())
        if this_year.empty and not prev_year_total:
            continue
        per_month = this_year.groupby("period")["amount"].sum()
        total = float(this_year["amount"].sum())
        by_category.append(
            {
                "category_id": category_id,
                "name": category.name,
                "color": category.color,
                "monthly": [float(per_month.get(p, 0.0)) for p in periods],
                "total": total,
                "previous_year": prev_year_total,
                "delta_pct": pct_change(total, prev_year_total),
            }
        )
    by_category.sort(key=lambda item: item["total"], reverse=True)

    return {
        "year": year,
        "totals": totals,
        "comparison": _comparison(totals, previous_totals, str(year - 1)),
        "months": [
            {
                "period": period,
                **_totals(row),
                "previous_year_expense": float(previous_year.iloc[i]["expense"]),
                "previous_year_income": float(previous_year.iloc[i]["income"]),
            }
            for i, (period, row) in enumerate(current_year.iterrows())
        ],
        "by_category": by_category,
    }


def compare_periods(session: Session, a: Month, b: Month) -> dict[str, Any]:
    """Compara dos meses cualesquiera (a = actual, b = base)."""
    first, last = min(a, b), max(a, b)
    frame = monthly_frame(session, first, last)
    current = _totals(frame.loc[str(a)])
    base = _totals(frame.loc[str(b)])
    categories = load_categories(session)
    exp_a = load_expenses(session, a.start, a.end).groupby("category_id")["amount"].sum()
    exp_b = load_expenses(session, b.start, b.end).groupby("category_id")["amount"].sum()
    rows = []
    for category_id, category in categories.items():
        va, vb = float(exp_a.get(category_id, 0.0)), float(exp_b.get(category_id, 0.0))
        if va or vb:
            rows.append(
                {
                    "category_id": category_id,
                    "name": category.name,
                    "color": category.color,
                    "current": va,
                    "base": vb,
                    "delta": va - vb,
                    "delta_pct": pct_change(va, vb),
                }
            )
    rows.sort(key=lambda item: abs(item["delta"]), reverse=True)
    return {
        "period": str(a),
        "totals": current,
        "comparison": _comparison(current, base, str(b)),
        "by_category": rows,
    }
