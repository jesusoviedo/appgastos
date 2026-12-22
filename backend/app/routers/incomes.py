import datetime as dt
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlmodel import Session, col, select

from app.config import get_settings
from app.db import get_session
from app.models import (
    Account,
    CopyRecurringRequest,
    Income,
    IncomeCategory,
    IncomeCreate,
    IncomeRead,
    IncomeUpdate,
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

router = APIRouter(prefix="/api/incomes", tags=["Ingresos"])


def _get_or_404(session: Session, income_id: int) -> Income:
    income = session.get(Income, income_id)
    if income is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ingreso no encontrado")
    return income


def _check_category(session: Session, category_id: int | None) -> None:
    if category_id is not None and session.get(IncomeCategory, category_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La categoría no existe")


def _check_account(session: Session, account_id: int | None) -> None:
    if account_id is not None and session.get(Account, account_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La cuenta no existe")


@router.get("/suggestions", response_model=list[Suggestion])
def suggest_incomes(
    q: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
    session: Session = Depends(get_session),
) -> list[Suggestion]:
    """Descripciones ya usadas que contienen `q`, con la categoría y el monto más recientes."""
    query = select(Income).order_by(col(Income.date).desc(), col(Income.id).desc()).limit(2000)
    if q.strip():
        query = query.where(
            col(Income.description).ilike(f"%{escape_like(q.strip())}%", escape="\\")
        )
    return build_suggestions(session.exec(query), q, limit)


@router.get("/export")
def export_incomes(
    start: dt.date | None = None,
    end: dt.date | None = None,
    session: Session = Depends(get_session),
) -> Response:
    """Descarga los ingresos (entre `start` y `end`, ambos incluidos) como CSV."""
    if start and end and start > end:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La fecha inicial es posterior")
    query = select(Income).order_by(col(Income.date), col(Income.id))
    if start:
        query = query.where(Income.date >= start)
    if end:
        query = query.where(Income.date <= end)
    names = {c.id: c.name for c in session.exec(select(IncomeCategory))}
    accounts = {a.id: a.name for a in session.exec(select(Account))}
    base = get_settings().currency_code
    rows = [
        [
            i.date.isoformat(),
            safe_cell(i.description),
            safe_cell(names.get(i.category_id, "") if i.category_id else ""),
            safe_cell(accounts.get(i.account_id, "") if i.account_id else ""),
            "Fijo" if i.is_recurring else "Extra",
            format_amount(i.amount),
            i.currency or base,
            format_amount(i.exchange_rate or Decimal(1)),
            format_amount(to_base(i.amount, i.exchange_rate)),
        ]
        for i in session.exec(query)
    ]
    return csv_response(
        export_filename("ingresos", start, end),
        [
            "Fecha",
            "Descripción",
            "Categoría",
            "Cuenta",
            "Tipo",
            "Monto",
            "Moneda",
            "Cotización",
            f"Monto en {base}",
        ],
        rows,
    )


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
def create_income(
    data: IncomeCreate,
    idempotency_key: IdempotencyKey = None,
    session: Session = Depends(get_session),
) -> Income:
    _check_category(session, data.category_id)
    _check_account(session, data.account_id)
    values = data.model_dump()
    values["currency"], values["exchange_rate"] = normalize_currency(
        data.currency, data.exchange_rate
    )
    income = Income.model_validate(values)
    return create_once(session, Income, idempotency_key, income)


@router.patch("/{income_id}", response_model=IncomeRead)
def update_income(
    income_id: int, data: IncomeUpdate, session: Session = Depends(get_session)
) -> Income:
    income = _get_or_404(session, income_id)
    changes = data.model_dump(exclude_unset=True)
    _check_category(session, changes.get("category_id"))
    _check_account(session, changes.get("account_id"))
    apply_currency_changes(changes, income)
    income.sqlmodel_update(changes)
    session.add(income)
    session.commit()
    session.refresh(income)
    return income


@router.delete("/{income_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_income(income_id: int, session: Session = Depends(get_session)) -> None:
    session.delete(_get_or_404(session, income_id))
    session.commit()


def _pending_recurring(session: Session, target: Month) -> list[tuple[Income, dt.date]]:
    """Ingresos fijos del mes anterior que todavía no están en `target` (misma descripción)."""
    source = target.shift(-1)
    source_items = session.exec(
        select(Income)
        .where(Income.is_recurring, Income.date >= source.start, Income.date < source.end)
        .order_by(Income.date, Income.id)
    ).all()
    existing = {
        i.description.lower()
        for i in session.exec(
            select(Income).where(Income.date >= target.start, Income.date < target.end)
        )
    }
    pending: list[tuple[Income, dt.date]] = []
    for item in source_items:
        if item.description.lower() in existing:
            continue
        existing.add(item.description.lower())
        pending.append((item, same_day_in_month(item.date, target)))
    return pending


@router.get("/copy-recurring", response_model=list[RecurringCandidate])
def preview_copy_recurring(
    month: MonthQuery, session: Session = Depends(get_session)
) -> list[RecurringCandidate]:
    """Qué ingresos fijos se copiarían al mes indicado, para revisarlos antes."""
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


@router.post("/copy-recurring", response_model=list[IncomeRead])
def copy_recurring_incomes(
    month: MonthQuery,
    data: CopyRecurringRequest | None = None,
    session: Session = Depends(get_session),
) -> list[Income]:
    """Copia al mes indicado los ingresos fijos del mes anterior (sin duplicar por descripción).

    Sin cuerpo copia todos con su monto; con `items` copia solo esos, con el monto indicado.
    """
    amounts: dict[int, Decimal] | None = (
        None if data is None else {i.source_id: i.amount for i in data.items}
    )
    created: list[Income] = []
    for item, date in _pending_recurring(session, parse_month(month)):
        if amounts is not None and item.id not in amounts:
            continue
        created.append(
            Income(
                amount=item.amount if amounts is None else amounts[item.id],
                date=date,
                description=item.description,
                category_id=item.category_id,
                is_recurring=True,
                account_id=item.account_id,
                currency=item.currency,
                exchange_rate=item.exchange_rate,
            )
        )
    session.add_all(created)
    session.commit()
    for income in created:
        session.refresh(income)
    return created
