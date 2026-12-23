"""Patrimonio neto."""

import datetime as dt

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.periods import Month
from app.services import projection
from app.services.net_worth import net_worth_report

TODAY = dt.date(2026, 12, 21)


def _expense(client: TestClient, category_id: int, amount: float, date: str, **extra) -> None:
    body = {"amount": amount, "date": date, "description": "Gasto", "category_id": category_id}
    assert client.post("/api/expenses", json=body | extra).status_code == 201


def _income(client: TestClient, amount: float, date: str) -> None:
    body = {"amount": amount, "date": date, "description": "Sueldo"}
    assert client.post("/api/incomes", json=body).status_code == 201


def test_empty_database(session: Session) -> None:
    report = net_worth_report(session, TODAY)
    assert report["current"]["net_worth"] == 0
    assert report["history"] == [] and report["projection"] == []
    assert report["first_period"] is None and report["has_accounts"] is False


def test_without_accounts_it_is_the_accumulated_savings(
    client: TestClient, session: Session, category_id: int
) -> None:
    _income(client, 1_000_000, "2026-11-01")
    _expense(client, category_id, 300_000, "2026-11-10")
    _expense(client, category_id, 100_000, "2026-12-10")
    _expense(client, category_id, 50_000, "2026-12-28")  # con fecha futura: todavía no cuenta
    report = net_worth_report(session, TODAY)
    assert report["current"]["net_worth"] == 600_000
    assert report["current"]["accumulated_savings"] == 600_000
    assert report["first_period"] == "2026-11"
    assert report["history"] == [
        {"period": "2026-11", "net_worth": 700_000, "change": 700_000},
        {"period": "2026-12", "net_worth": 600_000, "change": -100_000},
    ]
    # Pasado el 28, sí cuenta.
    later = net_worth_report(session, dt.date(2026, 12, 31))
    assert later["current"]["net_worth"] == 550_000


def test_initial_balances_add_from_the_start(
    client: TestClient, session: Session, category_id: int
) -> None:
    client.post(
        "/api/accounts", json={"name": "Banco", "kind": "bank", "initial_balance": 2_000_000}
    )
    _income(client, 500_000, "2026-11-01")
    report = net_worth_report(session, TODAY)
    assert report["has_accounts"] is True
    assert report["current"]["initial_balances"] == 2_000_000
    assert report["current"]["net_worth"] == 2_500_000
    # El primer mes cambia solo por lo ahorrado, no por el saldo inicial.
    assert report["history"][0] == {"period": "2026-11", "net_worth": 2_500_000, "change": 500_000}


def test_installment_purchase_subtracts_the_whole_amount_when_bought(
    client: TestClient, session: Session, category_id: int
) -> None:
    _income(client, 3_000_000, "2026-11-01")
    before = net_worth_report(session, TODAY)["current"]["net_worth"]
    plan = {
        "description": "Heladera",
        "total_amount": 1_200_000,
        "count": 12,
        "start_date": "2026-12-05",
        "category_id": category_id,
    }
    assert client.post("/api/installments", json=plan).status_code == 201
    current = net_worth_report(session, TODAY)["current"]
    assert current["pending_installments"] == 1_100_000  # ya venció la primera
    assert current["net_worth"] == before - 1_200_000
    # En noviembre todavía no existía la compra.
    history = net_worth_report(session, TODAY)["history"]
    assert history[0]["net_worth"] == 3_000_000


def test_extra_currency_is_converted(
    client: TestClient, session: Session, category_id: int
) -> None:
    _expense(client, category_id, 10, "2026-12-01", currency="USD", exchange_rate=7500)
    assert net_worth_report(session, TODAY)["current"]["net_worth"] == -75_000


def test_debts_and_goals_are_informative(
    client: TestClient, session: Session, category_id: int
) -> None:
    _income(client, 1_000_000, "2026-12-01")
    before = net_worth_report(session, TODAY)["current"]["net_worth"]
    debt = client.post(
        "/api/debts", json={"kind": "owe", "person": "Ana", "amount": 400_000, "date": "2026-12-02"}
    ).json()
    client.post(f"/api/debts/{debt['id']}/payments", json={"date": "2026-12-03", "amount": 150_000})
    client.post(
        "/api/debts",
        json={"kind": "owed", "person": "Luis", "amount": 90_000, "date": "2026-12-02"},
    )
    goal = client.post("/api/goals", json={"name": "Viaje", "target_amount": 900_000}).json()
    client.post(
        f"/api/goals/{goal['id']}/contributions", json={"date": "2026-12-05", "amount": 300_000}
    )
    current = net_worth_report(session, TODAY)["current"]
    assert current["net_worth"] == before  # prestar, pedir prestado, pagar o ahorrar no lo mueve
    assert (current["debts_owe"], current["debts_owed"], current["goals_saved"]) == (
        250_000,
        90_000,
        300_000,
    )


def test_projection_does_not_subtract_installments_twice(
    client: TestClient, session: Session, category_id: int
) -> None:
    for month in range(1, 12):
        _income(client, 1_000_000, f"2026-{month:02d}-01")
        _expense(client, category_id, 400_000, f"2026-{month:02d}-15")
    plan = {
        "description": "Tele",
        "total_amount": 600_000,
        "count": 6,
        "start_date": "2026-12-05",
        "category_id": category_id,
    }
    client.post("/api/installments", json=plan)
    report = net_worth_report(session, TODAY)
    forecast = projection.project(session, 6, Month(2027, 1))["forecast"]
    assert len(report["projection"]) == 6
    first = forecast[0]
    assert first["installments"] == 100_000
    expected = report["current"]["net_worth"] + first["balance"] + first["installments"]
    assert report["projection"][0] == {"period": "2027-01", "net_worth": round(expected, 2)}


def test_months_limits_the_history(client: TestClient, session: Session, category_id: int) -> None:
    for month in range(1, 13):
        _income(client, 100, f"2026-{month:02d}-01")
    assert len(net_worth_report(session, TODAY, months=3)["history"]) == 3
    assert [h["period"] for h in net_worth_report(session, TODAY, months=3)["history"]] == [
        "2026-10",
        "2026-11",
        "2026-12",
    ]


def test_endpoint(client: TestClient) -> None:
    response = client.get("/api/net-worth", params={"months": 12})
    assert response.status_code == 200
    assert set(response.json()) >= {"current", "history", "projection", "as_of", "has_accounts"}
    assert client.get("/api/net-worth", params={"months": 0}).status_code == 422
