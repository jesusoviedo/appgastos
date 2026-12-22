"""Copia automática de los frecuentes al empezar el mes."""

import datetime as dt

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import auto_recurring
from app.config import Settings
from app.models import Expense, Income, JobRun


class _Settings(Settings):
    """Con un «hoy» fijo, para no depender del reloj."""

    fixed_today: dt.date = dt.date(2026, 12, 3)

    def today(self) -> dt.date:
        return self.fixed_today


@pytest.fixture
def seeded(client: TestClient, category_id: int, income_category_id: int) -> None:
    client.post(
        "/api/expenses",
        json={
            "amount": 1500000,
            "date": "2026-11-05",
            "description": "Alquiler",
            "category_id": category_id,
            "is_recurring": True,
        },
    )
    client.post(
        "/api/expenses",
        json={
            "amount": 80000,
            "date": "2026-11-09",
            "description": "Cena",
            "category_id": category_id,
        },
    )
    client.post(
        "/api/incomes",
        json={
            "amount": 5000000,
            "date": "2026-11-01",
            "description": "Sueldo",
            "category_id": income_category_id,
            "is_recurring": True,
        },
    )


def _settings(**extra) -> _Settings:
    return _Settings(auto_copy_recurring=True, **extra)


def test_copies_recurring_once_per_month(session: Session, seeded: None) -> None:
    result = auto_recurring.run_once(session, _settings())
    assert result is not None
    assert (result.month, result.expenses, result.incomes) == ("2026-12", 1, 1)
    december = session.exec(select(Expense).where(Expense.date >= dt.date(2026, 12, 1))).all()
    assert [(e.description, e.date) for e in december] == [("Alquiler", dt.date(2026, 12, 5))]
    assert len(session.exec(select(Income).where(Income.date >= dt.date(2026, 12, 1))).all()) == 1
    # Segunda pasada: ya quedó registrado.
    assert auto_recurring.run_once(session, _settings()) is None


def test_deleted_copy_is_not_created_again(session: Session, seeded: None) -> None:
    auto_recurring.run_once(session, _settings())
    for expense in session.exec(select(Expense).where(Expense.date >= dt.date(2026, 12, 1))):
        session.delete(expense)
    session.commit()
    assert auto_recurring.run_once(session, _settings()) is None
    assert not session.exec(select(Expense).where(Expense.date >= dt.date(2026, 12, 1))).all()


def test_waits_for_the_configured_day(session: Session, seeded: None) -> None:
    settings = _settings(auto_copy_day=10)
    assert auto_recurring.run_once(session, settings) is None
    assert session.get(JobRun, "recurring:2026-12") is None
    settings.fixed_today = dt.date(2026, 12, 10)
    assert auto_recurring.run_once(session, settings) is not None


def test_next_month_runs_again(session: Session, seeded: None) -> None:
    auto_recurring.run_once(session, _settings())
    january = _settings(fixed_today=dt.date(2027, 1, 2))
    result = auto_recurring.run_once(session, january)
    assert result is not None and result.month == "2027-01" and result.expenses == 1


def test_does_not_duplicate_what_was_copied_by_hand(
    client: TestClient, session: Session, seeded: None
) -> None:
    assert (
        client.post("/api/expenses/copy-recurring", params={"month": "2026-12"}).status_code == 200
    )
    result = auto_recurring.run_once(session, _settings())
    assert result is not None and result.expenses == 0
