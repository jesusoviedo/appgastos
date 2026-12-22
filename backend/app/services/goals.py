"""Progreso de las metas de ahorro."""

import datetime as dt
from decimal import ROUND_CEILING, Decimal

from sqlalchemy import func
from sqlmodel import Session, select

from app.models import GoalContribution, GoalRead, SavingsGoal

ZERO = Decimal(0)


def months_between(start: dt.date, end: dt.date) -> int:
    """Meses que faltan para `end`, contando el mes en curso como uno entero (mínimo 1)."""
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day >= start.day:
        months += 1
    return max(months, 1)


def goal_progress(goal: SavingsGoal, saved: Decimal, today: dt.date) -> GoalRead:
    remaining = max(goal.target_amount - saved, ZERO)
    percent = float(saved / goal.target_amount * 100) if goal.target_amount else 0.0
    months_left: int | None = None
    monthly_needed: Decimal | None = None
    if remaining == 0:
        status = "done"
    elif goal.target_date is not None and goal.target_date < today:
        status = "late"
    else:
        status = "open"
    if status == "open" and goal.target_date is not None:
        months_left = months_between(today, goal.target_date)
        monthly_needed = (remaining / months_left).quantize(Decimal(1), rounding=ROUND_CEILING)
    return GoalRead.model_validate(
        goal,
        update={
            "saved": saved,
            "remaining": remaining,
            "percent": round(percent, 1),
            "status": status,
            "months_left": months_left,
            "monthly_needed": monthly_needed,
        },
    )


def saved_by_goal(session: Session) -> dict[int, Decimal]:
    rows = session.exec(
        select(GoalContribution.goal_id, func.sum(GoalContribution.amount)).group_by(
            GoalContribution.goal_id
        )
    ).all()
    return {goal_id: Decimal(str(total or 0)) for goal_id, total in rows}


def list_goals(session: Session, today: dt.date) -> list[GoalRead]:
    saved = saved_by_goal(session)
    goals = session.exec(select(SavingsGoal).order_by(SavingsGoal.id)).all()
    return [goal_progress(goal, saved.get(goal.id, ZERO), today) for goal in goals]
