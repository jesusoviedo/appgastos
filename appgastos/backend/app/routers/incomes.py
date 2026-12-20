from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, col, select

from app.db import get_session
from app.models import Income, IncomeCreate, IncomeRead, IncomeUpdate
from app.periods import same_day_in_month
from app.routers.common import MonthQuery, OptionalMonthQuery, parse_month

router = APIRouter(prefix="/api/incomes", tags=["Ingresos"])


def _get_or_404(session: Session, income_id: int) -> Income:
    income = session.get(Income, income_id)
    if income is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ingreso no encontrado")
    return income


@router.get("", response_model=list[IncomeRead])
def list_incomes(
    month: OptionalMonthQuery = None,
    is_recurring: bool | None = None,
    session: Session = Depends(get_session),
) -> list[Income]:
    """Lista ingresos, opcionalmente filtrados por mes (YYYY-MM) o tipo."""
    query = select(Income)
    if month:
        period = parse_month(month)
        query = query.where(Income.date >= period.start, Income.date < period.end)
    if is_recurring is not None:
        query = query.where(Income.is_recurring == is_recurring)
    query = query.order_by(col(Income.date).desc(), col(Income.id).desc())
    return list(session.exec(query))


@router.post("", response_model=IncomeRead, status_code=status.HTTP_201_CREATED)
def create_income(data: IncomeCreate, session: Session = Depends(get_session)) -> Income:
    income = Income.model_validate(data)
    session.add(income)
    session.commit()
    session.refresh(income)
    return income


@router.patch("/{income_id}", response_model=IncomeRead)
def update_income(
    income_id: int, data: IncomeUpdate, session: Session = Depends(get_session)
) -> Income:
    income = _get_or_404(session, income_id)
    income.sqlmodel_update(data.model_dump(exclude_unset=True))
    session.add(income)
    session.commit()
    session.refresh(income)
    return income


@router.delete("/{income_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_income(income_id: int, session: Session = Depends(get_session)) -> None:
    session.delete(_get_or_404(session, income_id))
    session.commit()


@router.post("/copy-recurring", response_model=list[IncomeRead])
def copy_recurring_incomes(
    month: MonthQuery, session: Session = Depends(get_session)
) -> list[Income]:
    """Copia al mes indicado los ingresos fijos del mes anterior (sin duplicar por descripción)."""
    target = parse_month(month)
    source = target.shift(-1)
    source_items = session.exec(
        select(Income).where(
            Income.is_recurring, Income.date >= source.start, Income.date < source.end
        )
    ).all()
    existing = {
        i.description.lower()
        for i in session.exec(
            select(Income).where(Income.date >= target.start, Income.date < target.end)
        )
    }
    created: list[Income] = []
    for item in source_items:
        if item.description.lower() in existing:
            continue
        existing.add(item.description.lower())
        created.append(
            Income(
                amount=item.amount,
                date=same_day_in_month(item.date, target),
                description=item.description,
                is_recurring=True,
            )
        )
    session.add_all(created)
    session.commit()
    for income in created:
        session.refresh(income)
    return created
