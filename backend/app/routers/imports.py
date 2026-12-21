"""Importación de movimientos desde un extracto: vista previa con duplicados y alta en bloque."""

import datetime as dt
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, col, select

from app.db import get_session
from app.models import (
    Account,
    Category,
    Expense,
    ImportCommitRequest,
    ImportPreviewRequest,
    ImportPreviewRow,
    ImportResult,
    Income,
    IncomeCategory,
)

router = APIRouter(prefix="/api/import", tags=["Importación"])


def _key(text: str) -> str:
    return " ".join(text.lower().split())


def _latest_categories(rows: list[tuple[str, int | None]]) -> dict[str, int]:
    """Categoría del movimiento más reciente de cada descripción (`rows` viene del más nuevo)."""
    found: dict[str, int] = {}
    for description, category_id in rows:
        if category_id is not None:
            found.setdefault(_key(description), category_id)
    return found


@router.post("/preview", response_model=list[ImportPreviewRow])
def preview_import(
    data: ImportPreviewRequest, session: Session = Depends(get_session)
) -> list[ImportPreviewRow]:
    """Para cada fila: si parece repetir un movimiento ya cargado y qué categoría sugerir.

    `exact`: misma fecha, monto y descripción. `similar`: misma fecha y monto, otra descripción.
    """
    if not data.rows:
        return []
    first = min(r.date for r in data.rows)
    last = max(r.date for r in data.rows)
    existing: dict[tuple[str, dt.date, Decimal], set[str]] = {}
    for kind, model in (("expense", Expense), ("income", Income)):
        for date, amount, description in session.exec(
            select(model.date, model.amount, model.description).where(
                model.date >= first, model.date <= last
            )
        ):
            existing.setdefault((kind, date, Decimal(amount)), set()).add(_key(description))

    expense_history = _latest_categories(
        list(
            session.exec(
                select(Expense.description, Expense.category_id)
                .order_by(col(Expense.date).desc(), col(Expense.id).desc())
                .limit(20000)
            )
        )
    )
    income_history = _latest_categories(
        list(
            session.exec(
                select(Income.description, Income.category_id)
                .order_by(col(Income.date).desc(), col(Income.id).desc())
                .limit(20000)
            )
        )
    )

    result = []
    for row in data.rows:
        same = existing.get((row.kind, row.date, row.amount))
        duplicate = None
        if same:
            duplicate = "exact" if _key(row.description) in same else "similar"
        history = expense_history if row.kind == "expense" else income_history
        result.append(
            ImportPreviewRow(duplicate=duplicate, category_id=history.get(_key(row.description)))
        )
    return result


@router.post("/commit", response_model=ImportResult, status_code=status.HTTP_201_CREATED)
def commit_import(
    data: ImportCommitRequest, session: Session = Depends(get_session)
) -> ImportResult:
    """Crea todos los movimientos en una sola operación: o entran todos o ninguno."""
    if data.account_id is not None and session.get(Account, data.account_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La cuenta no existe")
    expense_categories = {c.id for c in session.exec(select(Category))}
    income_categories = {c.id for c in session.exec(select(IncomeCategory))}
    for number, row in enumerate(data.rows, start=1):
        if row.kind == "expense" and row.category_id not in expense_categories:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"Fila {number}: elegí una categoría de gastos",
            )
        if (
            row.kind == "income"
            and row.category_id is not None
            and row.category_id not in income_categories
        ):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"Fila {number}: la categoría de ingresos no existe",
            )
    expenses = incomes = 0
    for row in data.rows:
        if row.kind == "expense":
            session.add(
                Expense(
                    amount=row.amount,
                    date=row.date,
                    description=row.description.strip(),
                    category_id=row.category_id,
                    is_recurring=False,
                    account_id=data.account_id,
                )
            )
            expenses += 1
        else:
            session.add(
                Income(
                    amount=row.amount,
                    date=row.date,
                    description=row.description.strip(),
                    is_recurring=False,
                    category_id=row.category_id,
                    account_id=data.account_id,
                )
            )
            incomes += 1
    session.commit()
    return ImportResult(expenses=expenses, incomes=incomes)
