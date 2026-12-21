"""Estado de los presupuestos mensuales por categoría."""

from typing import Any

from sqlmodel import Session, select

from app.models import Budget
from app.periods import Month
from app.services.data import load_categories, load_expenses

WARNING_PCT = 80.0
OVER_PCT = 100.0


def level_for(pct: float) -> str:
    if pct >= OVER_PCT:
        return "over"
    if pct >= WARNING_PCT:
        return "warning"
    return "ok"


def budget_status(session: Session, month: Month) -> dict[str, Any]:
    """Gasto del mes frente al límite de cada categoría con presupuesto (en moneda principal)."""
    spent = load_expenses(session, month.start, month.end).groupby("category_id")["amount"].sum()
    categories = load_categories(session)
    items = []
    for budget in session.exec(select(Budget)):
        category = categories.get(budget.category_id)
        if category is None:
            continue
        limit = float(budget.amount)
        used = float(spent.get(budget.category_id, 0.0))
        pct = used / limit * 100 if limit else 0.0
        items.append(
            {
                "category_id": budget.category_id,
                "name": category.name,
                "color": category.color,
                "limit": limit,
                "spent": round(used, 2),
                "remaining": round(limit - used, 2),
                "pct": round(pct, 1),
                "level": level_for(pct),
            }
        )
    items.sort(key=lambda item: item["pct"], reverse=True)
    budgeted = {item["category_id"] for item in items}
    total_limit = sum(item["limit"] for item in items)
    total_spent = sum(item["spent"] for item in items)
    return {
        "period": str(month),
        "items": items,
        "total_limit": round(total_limit, 2),
        "total_spent": round(total_spent, 2),
        "unbudgeted_spent": round(float(sum(v for k, v in spent.items() if k not in budgeted)), 2),
    }
