import datetime as dt
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import selectinload
from sqlmodel import Session, col, select

from app.config import get_settings
from app.db import get_session
from app.models import (
    Account,
    Category,
    CopyRecurringRequest,
    Expense,
    ExpenseCreate,
    ExpenseRead,
    ExpenseTag,
    ExpenseUpdate,
    RecurringCandidate,
    Suggestion,
)
from app.periods import Month, same_day_in_month
from app.routers.common import (
    IdempotencyKey,
    MonthQuery,
    OptionalMonthQuery,
    create_once,
    escape_like,
    parse_month,
)
from app.services.export import csv_response, export_filename, format_amount, safe_cell
from app.services.money import apply_currency_changes, normalize_currency, to_base
from app.services.suggestions import build_suggestions
from app.services.tags import resolve_tags

router = APIRouter(prefix="/api/expenses", tags=["Gastos"])


def _get_or_404(session: Session, expense_id: int) -> Expense:
    expense = session.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gasto no encontrado")
    return expense


def _check_category(session: Session, category_id: int) -> None:
    if session.get(Category, category_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La categoría no existe")


def _check_account(session: Session, account_id: int | None) -> None:
    if account_id is not None and session.get(Account, account_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La cuenta no existe")


@router.get("/suggestions", response_model=list[Suggestion])
def suggest_expenses(
    q: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
    session: Session = Depends(get_session),
) -> list[Suggestion]:
    """Descripciones ya usadas que contienen `q`, con la categoría y el monto más recientes."""
    query = select(Expense).order_by(col(Expense.date).desc(), col(Expense.id).desc()).limit(2000)
    if q.strip():
        query = query.where(
            col(Expense.description).ilike(f"%{escape_like(q.strip())}%", escape="\\")
        )
    return build_suggestions(session.exec(query), q, limit)


@router.get("/export")
def export_expenses(
    start: dt.date | None = None,
    end: dt.date | None = None,
    session: Session = Depends(get_session),
) -> Response:
    """Descarga los gastos (entre `start` y `end`, ambos incluidos) como CSV."""
    if start and end and start > end:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La fecha inicial es posterior")
    query = (
        select(Expense)
        .options(selectinload(Expense.tags))  # type: ignore[arg-type]
        .order_by(col(Expense.date), col(Expense.id))
    )
    if start:
        query = query.where(Expense.date >= start)
    if end:
        query = query.where(Expense.date <= end)
    names = {c.id: c.name for c in session.exec(select(Category))}
    accounts = {a.id: a.name for a in session.exec(select(Account))}
    base = get_settings().currency_code
    rows = [
        [
            e.date.isoformat(),
            safe_cell(e.description),
            safe_cell(names.get(e.category_id, "")),
            safe_cell(", ".join(sorted(t.name for t in e.tags))),
            safe_cell(accounts.get(e.account_id, "") if e.account_id else ""),
            "Frecuente" if e.is_recurring else "Variable",
            format_amount(e.amount),
            e.currency or base,
            format_amount(e.exchange_rate or Decimal(1)),
            format_amount(to_base(e.amount, e.exchange_rate)),
        ]
        for e in session.exec(query)
    ]
    return csv_response(
        export_filename("gastos", start, end),
        [
            "Fecha",
            "Descripción",
            "Categoría",
            "Etiquetas",
            "Cuenta",
            "Tipo",
            "Monto",
            "Moneda",
            "Cotización",
            f"Monto en {base}",
        ],
        rows,
    )


@router.get("", response_model=list[ExpenseRead])
def list_expenses(
    month: OptionalMonthQuery = None,
    category_id: int | None = None,
    is_recurring: bool | None = None,
    tag_id: int | None = None,
    account_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[Expense]:
    """Lista gastos; filtra por mes (YYYY-MM), categoría, tipo, etiqueta o cuenta."""
    query = select(Expense).options(selectinload(Expense.tags))  # type: ignore[arg-type]
    if month:
        period = parse_month(month)
        query = query.where(Expense.date >= period.start, Expense.date < period.end)
    if category_id is not None:
        query = query.where(Expense.category_id == category_id)
    if is_recurring is not None:
        query = query.where(Expense.is_recurring == is_recurring)
    if tag_id is not None:
        query = query.where(
            col(Expense.id).in_(select(ExpenseTag.expense_id).where(ExpenseTag.tag_id == tag_id))
        )
    if account_id is not None:
        query = query.where(Expense.account_id == account_id)
    query = query.order_by(col(Expense.date).desc(), col(Expense.id).desc())
    return list(session.exec(query))


@router.post("", response_model=ExpenseRead, status_code=status.HTTP_201_CREATED)
def create_expense(
    data: ExpenseCreate,
    idempotency_key: IdempotencyKey = None,
    session: Session = Depends(get_session),
) -> Expense:
    _check_category(session, data.category_id)
    _check_account(session, data.account_id)
    values = data.model_dump(exclude={"tags"})
    values["currency"], values["exchange_rate"] = normalize_currency(
        data.currency, data.exchange_rate
    )
    expense = Expense.model_validate(values)
    expense.tags = resolve_tags(session, data.tags)
    return create_once(session, Expense, idempotency_key, expense)


@router.patch("/{expense_id}", response_model=ExpenseRead)
def update_expense(
    expense_id: int, data: ExpenseUpdate, session: Session = Depends(get_session)
) -> Expense:
    expense = _get_or_404(session, expense_id)
    changes = data.model_dump(exclude_unset=True)
    tag_names = changes.pop("tags", None)
    if changes.get("category_id") is not None:
        _check_category(session, changes["category_id"])
    _check_account(session, changes.get("account_id"))
    apply_currency_changes(changes, expense)
    expense.sqlmodel_update(changes)
    if tag_names is not None:
        expense.tags = resolve_tags(session, tag_names)
    session.add(expense)
    session.commit()
    session.refresh(expense)
    return expense


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(expense_id: int, session: Session = Depends(get_session)) -> None:
    session.delete(_get_or_404(session, expense_id))
    session.commit()


def _pending_recurring(session: Session, target: Month) -> list[tuple[Expense, dt.date]]:
    """Gastos frecuentes del mes anterior que todavía no están en `target`, con su nueva fecha.

    Un gasto ya está si hay otro con la misma descripción y categoría en el mes destino.
    """
    source = target.shift(-1)
    source_items = session.exec(
        select(Expense)
        .where(Expense.is_recurring, Expense.date >= source.start, Expense.date < source.end)
        .order_by(Expense.date, Expense.id)
    ).all()
    existing = {
        (e.description.lower(), e.category_id)
        for e in session.exec(
            select(Expense).where(Expense.date >= target.start, Expense.date < target.end)
        )
    }
    pending: list[tuple[Expense, dt.date]] = []
    for item in source_items:
        key = (item.description.lower(), item.category_id)
        if key in existing:
            continue
        existing.add(key)
        pending.append((item, same_day_in_month(item.date, target)))
    return pending


@router.get("/copy-recurring", response_model=list[RecurringCandidate])
def preview_copy_recurring(
    month: MonthQuery, session: Session = Depends(get_session)
) -> list[RecurringCandidate]:
    """Qué gastos frecuentes se copiarían al mes indicado, para revisarlos antes."""
    return [
        RecurringCandidate(
            source_id=item.id,
            description=item.description,
            category_id=item.category_id,
            amount=item.amount,
            currency=item.currency,
            date=date,
        )
        for item, date in _pending_recurring(session, parse_month(month))
        if item.id is not None
    ]


@router.post("/copy-recurring", response_model=list[ExpenseRead])
def copy_recurring_expenses(
    month: MonthQuery,
    data: CopyRecurringRequest | None = None,
    session: Session = Depends(get_session),
) -> list[Expense]:
    """Copia al mes indicado los gastos frecuentes del mes anterior.

    No duplica los que ya existen en el mes destino (misma descripción y categoría). Sin cuerpo
    copia todos con su monto; con `items` copia solo esos, con el monto indicado.
    """
    amounts: dict[int, Decimal] | None = (
        None if data is None else {i.source_id: i.amount for i in data.items}
    )
    created: list[Expense] = []
    for item, date in _pending_recurring(session, parse_month(month)):
        if amounts is not None and item.id not in amounts:
            continue
        copy = Expense(
            amount=item.amount if amounts is None else amounts[item.id],
            date=date,
            description=item.description,
            category_id=item.category_id,
            is_recurring=True,
            account_id=item.account_id,
            currency=item.currency,
            exchange_rate=item.exchange_rate,
        )
        copy.tags = list(item.tags)
        created.append(copy)
    session.add_all(created)
    session.commit()
    for expense in created:
        session.refresh(expense)
    return created
