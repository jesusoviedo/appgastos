from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, col, select

from app.db import get_session
from app.models import Category, Expense, ExpenseCreate, ExpenseRead, ExpenseUpdate
from app.periods import same_day_in_month
from app.routers.common import MonthQuery, OptionalMonthQuery, parse_month

router = APIRouter(prefix="/api/expenses", tags=["Gastos"])


def _get_or_404(session: Session, expense_id: int) -> Expense:
    expense = session.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gasto no encontrado")
    return expense


def _check_category(session: Session, category_id: int) -> None:
    if session.get(Category, category_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La categoría no existe")


@router.get("", response_model=list[ExpenseRead])
def list_expenses(
    month: OptionalMonthQuery = None,
    category_id: int | None = None,
    is_recurring: bool | None = None,
    session: Session = Depends(get_session),
) -> list[Expense]:
    """Lista gastos, opcionalmente filtrados por mes (YYYY-MM), categoría o tipo."""
    query = select(Expense)
    if month:
        period = parse_month(month)
        query = query.where(Expense.date >= period.start, Expense.date < period.end)
    if category_id is not None:
        query = query.where(Expense.category_id == category_id)
    if is_recurring is not None:
        query = query.where(Expense.is_recurring == is_recurring)
    query = query.order_by(col(Expense.date).desc(), col(Expense.id).desc())
    return list(session.exec(query))


@router.post("", response_model=ExpenseRead, status_code=status.HTTP_201_CREATED)
def create_expense(data: ExpenseCreate, session: Session = Depends(get_session)) -> Expense:
    _check_category(session, data.category_id)
    expense = Expense.model_validate(data)
    session.add(expense)
    session.commit()
    session.refresh(expense)
    return expense


@router.patch("/{expense_id}", response_model=ExpenseRead)
def update_expense(
    expense_id: int, data: ExpenseUpdate, session: Session = Depends(get_session)
) -> Expense:
    expense = _get_or_404(session, expense_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("category_id") is not None:
        _check_category(session, changes["category_id"])
    expense.sqlmodel_update(changes)
    session.add(expense)
    session.commit()
    session.refresh(expense)
    return expense


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(expense_id: int, session: Session = Depends(get_session)) -> None:
    session.delete(_get_or_404(session, expense_id))
    session.commit()


@router.post("/copy-recurring", response_model=list[ExpenseRead])
def copy_recurring_expenses(
    month: MonthQuery, session: Session = Depends(get_session)
) -> list[Expense]:
    """Copia al mes indicado los gastos frecuentes del mes anterior.

    No duplica los que ya existen en el mes destino (misma descripción y categoría).
    """
    target = parse_month(month)
    source = target.shift(-1)
    source_items = session.exec(
        select(Expense).where(
            Expense.is_recurring,
            Expense.date >= source.start,
            Expense.date < source.end,
        )
    ).all()
    existing = {
        (e.description.lower(), e.category_id)
        for e in session.exec(
            select(Expense).where(Expense.date >= target.start, Expense.date < target.end)
        )
    }
    created: list[Expense] = []
    for item in source_items:
        key = (item.description.lower(), item.category_id)
        if key in existing:
            continue
        existing.add(key)
        created.append(
            Expense(
                amount=item.amount,
                date=same_day_in_month(item.date, target),
                description=item.description,
                category_id=item.category_id,
                is_recurring=True,
            )
        )
    session.add_all(created)
    session.commit()
    for expense in created:
        session.refresh(expense)
    return created
