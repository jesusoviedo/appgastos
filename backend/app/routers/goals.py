from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, col, select

from app.config import get_settings
from app.db import get_session
from app.models import (
    GoalContribution,
    GoalContributionCreate,
    GoalContributionRead,
    GoalCreate,
    GoalRead,
    GoalUpdate,
    SavingsGoal,
)
from app.services.goals import goal_progress, list_goals, saved_by_goal

router = APIRouter(prefix="/api/goals", tags=["Metas de ahorro"])


def _get_or_404(session: Session, goal_id: int) -> SavingsGoal:
    goal = session.get(SavingsGoal, goal_id)
    if goal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Meta no encontrada")
    return goal


def _read(session: Session, goal: SavingsGoal) -> GoalRead:
    saved = saved_by_goal(session).get(goal.id, 0)
    return goal_progress(goal, saved, get_settings().today())


@router.get("", response_model=list[GoalRead])
def get_goals(session: Session = Depends(get_session)) -> list[GoalRead]:
    """Metas con lo ahorrado, lo que falta y cuánto aportar por mes para llegar a tiempo."""
    return list_goals(session, get_settings().today())


@router.post("", response_model=GoalRead, status_code=status.HTTP_201_CREATED)
def create_goal(data: GoalCreate, session: Session = Depends(get_session)) -> GoalRead:
    goal = SavingsGoal.model_validate(data)
    session.add(goal)
    session.commit()
    session.refresh(goal)
    return _read(session, goal)


@router.patch("/{goal_id}", response_model=GoalRead)
def update_goal(
    goal_id: int, data: GoalUpdate, session: Session = Depends(get_session)
) -> GoalRead:
    goal = _get_or_404(session, goal_id)
    goal.sqlmodel_update(data.model_dump(exclude_unset=True))
    session.add(goal)
    session.commit()
    session.refresh(goal)
    return _read(session, goal)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(goal_id: int, session: Session = Depends(get_session)) -> None:
    """Borra la meta y todos sus aportes."""
    session.delete(_get_or_404(session, goal_id))
    session.commit()


@router.get("/{goal_id}/contributions", response_model=list[GoalContributionRead])
def list_contributions(
    goal_id: int, session: Session = Depends(get_session)
) -> list[GoalContribution]:
    _get_or_404(session, goal_id)
    query = (
        select(GoalContribution)
        .where(GoalContribution.goal_id == goal_id)
        .order_by(col(GoalContribution.date).desc(), col(GoalContribution.id).desc())
    )
    return list(session.exec(query))


@router.post(
    "/{goal_id}/contributions",
    response_model=GoalContributionRead,
    status_code=status.HTTP_201_CREATED,
)
def add_contribution(
    goal_id: int, data: GoalContributionCreate, session: Session = Depends(get_session)
) -> GoalContribution:
    """Suma un aporte; con monto negativo registra un retiro (sin pasar de lo ahorrado)."""
    _get_or_404(session, goal_id)
    saved = saved_by_goal(session).get(goal_id, 0)
    if data.amount < 0 and saved + data.amount < 0:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "No podés retirar más de lo ahorrado"
        )
    contribution = GoalContribution.model_validate(data, update={"goal_id": goal_id})
    session.add(contribution)
    session.commit()
    session.refresh(contribution)
    return contribution


@router.delete("/{goal_id}/contributions/{contribution_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contribution(
    goal_id: int, contribution_id: int, session: Session = Depends(get_session)
) -> None:
    contribution = session.get(GoalContribution, contribution_id)
    if contribution is None or contribution.goal_id != goal_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aporte no encontrado")
    session.delete(contribution)
    session.commit()
