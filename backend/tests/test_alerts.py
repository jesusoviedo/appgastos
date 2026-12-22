"""Alertas inteligentes."""

import datetime as dt
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import Budget, Category, Expense, Income, InstallmentPlan
from app.periods import Month
from app.services.alerts import build_alerts

TODAY = dt.date(2026, 6, 15)
JUNE = Month(2026, 6)


def _category(session: Session, name: str) -> int:
    return session.exec(select(Category.id).where(Category.name == name)).one()


def _expense(session: Session, day: str, amount: int, category: str, **extra) -> None:
    session.add(
        Expense(
            amount=amount,
            date=dt.date.fromisoformat(day),
            description=extra.pop("description", category),
            category_id=_category(session, category),
            is_recurring=extra.pop("is_recurring", False),
            **extra,
        )
    )


def _six_months(session: Session, category: str, amounts: list[int]) -> None:
    months = ["2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05"]
    for month, amount in zip(months, amounts, strict=True):
        _expense(session, f"{month}-10", amount, category)


def _kinds(alerts: list[dict]) -> list[str]:
    return [a["kind"] for a in alerts]


def test_unusual_category_is_flagged(session: Session) -> None:
    _six_months(session, "Restaurantes", [100_000, 110_000, 95_000, 105_000, 100_000, 90_000])
    _expense(session, "2026-06-05", 400_000, "Restaurantes")
    session.commit()

    alerts = [a for a in build_alerts(session, JUNE, TODAY) if a["kind"] == "unusual_category"]
    assert len(alerts) == 1
    assert alerts[0]["category"] == "Restaurantes"
    assert alerts[0]["data"]["spent"] == 400_000
    assert 290 < alerts[0]["data"]["pct_over"] < 310


def test_usual_spending_is_not_flagged(session: Session) -> None:
    _six_months(session, "Restaurantes", [100_000, 110_000, 95_000, 105_000, 100_000, 90_000])
    _expense(session, "2026-06-05", 118_000, "Restaurantes")
    session.commit()
    assert "unusual_category" not in _kinds(build_alerts(session, JUNE, TODAY))


def test_short_history_does_not_alert(session: Session) -> None:
    for month in ("2026-04", "2026-05"):
        _expense(session, f"{month}-10", 100_000, "Ropa")
    _expense(session, "2026-06-05", 900_000, "Ropa")
    session.commit()
    assert "unusual_category" not in _kinds(build_alerts(session, JUNE, TODAY))


def test_installments_are_not_unusual(session: Session) -> None:
    _six_months(session, "Ropa", [100_000] * 6)
    plan = InstallmentPlan(
        description="Notebook",
        total_amount=900_000,
        count=1,
        start_date=dt.date(2026, 6, 5),
        category_id=_category(session, "Ropa"),
    )
    session.add(plan)
    session.flush()
    _expense(
        session, "2026-06-05", 900_000, "Ropa", installment_plan_id=plan.id, installment_number=1
    )
    session.commit()
    assert "unusual_category" not in _kinds(build_alerts(session, JUNE, TODAY))


def test_unusual_single_expense(session: Session) -> None:
    for month, amount in zip(
        ["2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05"],
        [40_000, 55_000, 45_000, 50_000, 48_000, 52_000],
        strict=True,
    ):
        _expense(session, f"{month}-10", amount, "Transporte")
    _expense(session, "2026-06-08", 600_000, "Transporte", description="Cubiertas")
    _expense(session, "2026-06-09", 60_000, "Transporte", description="Nafta")
    session.commit()

    spikes = [a for a in build_alerts(session, JUNE, TODAY) if a["kind"] == "unusual_expense"]
    assert [s["data"]["description"] for s in spikes] == ["Cubiertas"]
    assert spikes[0]["data"]["amount"] == 600_000


def test_budget_alerts_follow_levels(session: Session) -> None:
    category = _category(session, "Salud")
    session.add(Budget(category_id=category, amount=100_000))
    _expense(session, "2026-06-05", 85_000, "Salud")
    session.commit()
    alerts = [a for a in build_alerts(session, JUNE, TODAY) if a["kind"] == "budget"]
    assert [a["severity"] for a in alerts] == ["warning"]

    _expense(session, "2026-06-06", 30_000, "Salud")
    session.commit()
    alerts = [a for a in build_alerts(session, JUNE, TODAY) if a["kind"] == "budget"]
    assert [a["severity"] for a in alerts] == ["danger"]
    assert alerts[0]["data"]["pct"] == 115


def _stable_history(session: Session) -> None:
    for month in ("2026-03", "2026-04", "2026-05"):
        session.add(
            Income(amount=1_000_000, date=dt.date.fromisoformat(f"{month}-01"), description="S")
        )
        _expense(session, f"{month}-05", 400_000, "Vivienda", is_recurring=True)
        _expense(session, f"{month}-12", 300_000, "Supermercado")


def test_projection_warns_about_negative_close(session: Session) -> None:
    _stable_history(session)
    session.add(Income(amount=1_000_000, date=dt.date(2026, 6, 1), description="S"))
    _expense(session, "2026-06-05", 400_000, "Vivienda", is_recurring=True)
    _expense(session, "2026-06-10", 900_000, "Supermercado")
    session.commit()

    projection = [a for a in build_alerts(session, JUNE, TODAY) if a["kind"] == "projection"]
    assert len(projection) == 1
    assert projection[0]["severity"] == "danger"
    assert projection[0]["data"]["expected_balance"] < 0
    assert projection[0]["data"]["spent"] == 1_300_000


def test_projection_quiet_when_balance_is_healthy(session: Session) -> None:
    _stable_history(session)
    session.add(Income(amount=1_000_000, date=dt.date(2026, 6, 1), description="S"))
    _expense(session, "2026-06-05", 400_000, "Vivienda", is_recurring=True)
    session.commit()
    assert "projection" not in _kinds(build_alerts(session, JUNE, TODAY))


def test_projection_ignores_past_and_far_months(session: Session) -> None:
    _stable_history(session)
    _expense(session, "2026-05-20", 900_000, "Supermercado")
    session.commit()
    assert "projection" not in _kinds(build_alerts(session, Month(2026, 5), TODAY))
    assert "projection" not in _kinds(build_alerts(session, Month(2026, 9), TODAY))


def test_alerts_endpoint_shape_and_order(client: TestClient, session: Session) -> None:
    category = _category(session, "Salud")
    session.add(Budget(category_id=category, amount=100_000))
    _expense(session, "2026-05-05", 150_000, "Salud")
    session.commit()
    body = client.get("/api/alerts", params={"month": "2026-05"}).json()
    assert body["period"] == "2026-05"
    assert body["items"][0]["kind"] == "budget" and body["items"][0]["severity"] == "danger"
    assert client.get("/api/alerts", params={"month": "mal"}).status_code == 422
    assert "items" in client.get("/api/alerts").json()


# --- Deudas y metas -----------------------------------------------------------------------------
def test_debt_and_goal_alerts_only_in_the_current_month(session: Session) -> None:
    from app.models import Debt, SavingsGoal

    today = dt.date(2026, 12, 21)
    session.add_all(
        [
            Debt(
                kind="owe",
                person="Ana",
                amount=Decimal(1000),
                date=dt.date(2026, 11, 1),
                due_date=dt.date(2026, 12, 1),
            ),
            Debt(
                kind="owed",
                person="Luis",
                amount=Decimal(500),
                date=dt.date(2026, 11, 1),
                due_date=dt.date(2026, 12, 24),
            ),
            Debt(
                kind="owe",
                person="Lejos",
                amount=Decimal(500),
                date=dt.date(2026, 11, 1),
                due_date=dt.date(2027, 3, 1),
            ),
            Debt(kind="owe", person="Sin fecha", amount=Decimal(500), date=dt.date(2026, 11, 1)),
            SavingsGoal(
                name="Viaje", target_amount=Decimal(1000), target_date=dt.date(2026, 11, 30)
            ),
            SavingsGoal(
                name="Futura", target_amount=Decimal(1000), target_date=dt.date(2027, 5, 30)
            ),
        ]
    )
    session.commit()
    alerts = build_alerts(session, Month(2026, 12), today)
    by_kind = {a["kind"]: [x for x in alerts if x["kind"] == a["kind"]] for a in alerts}
    debts = by_kind["debt"]
    assert {a["data"]["person"] for a in debts} == {"Ana", "Luis"}
    ana = next(a for a in debts if a["data"]["person"] == "Ana")
    assert ana["severity"] == "danger" and ana["data"]["days"] == -20 and ":overdue:" in ana["id"]
    luis = next(a for a in debts if a["data"]["person"] == "Luis")
    assert luis["severity"] == "warning" and luis["data"]["days"] == 3
    assert [a["data"]["name"] for a in by_kind["goal"]] == ["Viaje"]
    # En otro mes no aparecen: dependen de «hoy».
    assert not [
        a for a in build_alerts(session, Month(2026, 11), today) if a["kind"] in ("debt", "goal")
    ]


def test_paid_debts_do_not_alert(session: Session) -> None:
    from app.models import Debt, DebtPayment

    debt = Debt(
        kind="owe",
        person="Ana",
        amount=Decimal(100),
        date=dt.date(2026, 11, 1),
        due_date=dt.date(2026, 12, 1),
    )
    session.add(debt)
    session.commit()
    session.add(DebtPayment(debt_id=debt.id, date=dt.date(2026, 12, 2), amount=Decimal(100)))
    session.commit()
    assert not [
        a
        for a in build_alerts(session, Month(2026, 12), dt.date(2026, 12, 21))
        if a["kind"] == "debt"
    ]
