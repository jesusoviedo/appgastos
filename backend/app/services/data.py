"""Carga de movimientos como DataFrames de pandas para los reportes."""

import datetime as dt

import pandas as pd
from sqlmodel import Session, select

from app.models import Category, Expense, Income
from app.periods import Month, month_range

EXPENSE_COLUMNS = ["date", "amount", "category_id", "is_recurring", "rate", "plan_id"]
INCOME_COLUMNS = ["date", "amount", "is_recurring", "rate"]


def _to_base(df: pd.DataFrame) -> None:
    """Pasa `amount` a la moneda principal (la cotización vacía vale 1) y descarta `rate`."""
    df["amount"] = df["amount"].astype(float) * pd.to_numeric(df["rate"]).astype(float).fillna(1.0)
    df.drop(columns="rate", inplace=True)


def load_expenses(session: Session, start: dt.date, end: dt.date) -> pd.DataFrame:
    rows = session.exec(
        select(
            Expense.date,
            Expense.amount,
            Expense.category_id,
            Expense.is_recurring,
            Expense.exchange_rate,
            Expense.installment_plan_id,
        ).where(Expense.date >= start, Expense.date < end)
    ).all()
    df = pd.DataFrame([tuple(r) for r in rows], columns=EXPENSE_COLUMNS)
    _to_base(df)
    df["is_recurring"] = df["is_recurring"].astype(bool)
    # Cuota: compra en cuotas que no se marcó como frecuente. Se proyecta aparte.
    df["is_installment"] = df["plan_id"].notna() & ~df["is_recurring"]
    df["period"] = [str(Month.of(d)) for d in df["date"]]
    return df


def load_incomes(session: Session, start: dt.date, end: dt.date) -> pd.DataFrame:
    rows = session.exec(
        select(Income.date, Income.amount, Income.is_recurring, Income.exchange_rate).where(
            Income.date >= start, Income.date < end
        )
    ).all()
    df = pd.DataFrame([tuple(r) for r in rows], columns=INCOME_COLUMNS)
    _to_base(df)
    df["period"] = [str(Month.of(d)) for d in df["date"]]
    return df


def load_categories(session: Session) -> dict[int, Category]:
    return {c.id: c for c in session.exec(select(Category)) if c.id is not None}


def monthly_frame(session: Session, first: Month, last: Month) -> pd.DataFrame:
    """Totales mensuales entre dos meses (incluidos), con ceros en los meses sin datos.

    Montos en la moneda principal. Columnas: income, expense, recurring, variable, installments
    (cuotas, que también cuentan dentro de `variable`) y balance. Índice: 'YYYY-MM'.
    """
    periods = [str(m) for m in month_range(first, last)]
    expenses = load_expenses(session, first.start, last.end)
    incomes = load_incomes(session, first.start, last.end)

    frame = pd.DataFrame(index=pd.Index(periods, name="period"))
    frame["income"] = incomes.groupby("period")["amount"].sum()
    frame["expense"] = expenses.groupby("period")["amount"].sum()
    frame["recurring"] = expenses[expenses["is_recurring"]].groupby("period")["amount"].sum()
    frame["variable"] = expenses[~expenses["is_recurring"]].groupby("period")["amount"].sum()
    frame["installments"] = expenses[expenses["is_installment"]].groupby("period")["amount"].sum()
    frame = frame.fillna(0.0)
    frame["balance"] = frame["income"] - frame["expense"]
    return frame


def first_data_month(session: Session) -> Month | None:
    dates = [
        session.exec(select(Expense.date).order_by(Expense.date).limit(1)).first(),
        session.exec(select(Income.date).order_by(Income.date).limit(1)).first(),
    ]
    present = [d for d in dates if d is not None]
    return Month.of(min(present)) if present else None
