"""Metas de ahorro y deudas o préstamos."""

import datetime as dt
from decimal import Decimal

from fastapi.testclient import TestClient

from app.models import Debt, SavingsGoal
from app.services.debts import debt_progress
from app.services.goals import goal_progress, months_between

TODAY = dt.date(2026, 12, 21)


def _in_days(days: int) -> str:
    return (dt.date.today() + dt.timedelta(days=days)).isoformat()


# --- Metas: lógica -------------------------------------------------------------------------------
def test_months_between_counts_the_current_month_as_one() -> None:
    assert months_between(TODAY, dt.date(2026, 12, 31)) == 1
    assert months_between(TODAY, dt.date(2027, 1, 10)) == 1
    assert months_between(TODAY, dt.date(2027, 1, 25)) == 2
    assert months_between(TODAY, dt.date(2027, 12, 21)) == 13


def test_goal_with_date_suggests_a_monthly_amount() -> None:
    goal = SavingsGoal(
        id=1, name="Viaje", target_amount=Decimal(12_000_000), target_date=dt.date(2027, 6, 21)
    )
    progress = goal_progress(goal, Decimal(2_000_000), TODAY)
    assert progress.status == "open"
    assert progress.remaining == Decimal(10_000_000)
    assert progress.percent == 16.7
    assert progress.months_left == 7
    assert progress.monthly_needed == Decimal(1_428_572)  # 10M / 7, redondeado hacia arriba


def test_goal_without_date_has_no_monthly_amount() -> None:
    goal = SavingsGoal(id=1, name="Colchón", target_amount=Decimal(1000))
    progress = goal_progress(goal, Decimal(100), TODAY)
    assert progress.status == "open"
    assert progress.monthly_needed is None and progress.months_left is None


def test_goal_status_done_and_late() -> None:
    done = goal_progress(
        SavingsGoal(id=1, name="A", target_amount=Decimal(100)), Decimal(150), TODAY
    )
    assert done.status == "done" and done.remaining == 0 and done.percent == 150.0
    late = goal_progress(
        SavingsGoal(id=2, name="B", target_amount=Decimal(100), target_date=dt.date(2026, 11, 1)),
        Decimal(10),
        TODAY,
    )
    assert late.status == "late" and late.monthly_needed is None


# --- Metas: API ----------------------------------------------------------------------------------
def test_goal_flow(client: TestClient) -> None:
    created = client.post(
        "/api/goals",
        json={"name": "  Notebook ", "target_amount": 4000000, "target_date": _in_days(95)},
    )
    assert created.status_code == 201
    goal = created.json()
    assert goal["name"] == "Notebook" and goal["saved"] == 0 and goal["status"] == "open"
    assert goal["monthly_needed"] > 0

    url = f"/api/goals/{goal['id']}/contributions"
    first = client.post(url, json={"date": "2026-12-01", "amount": 1000000, "note": "Sueldo"})
    assert first.status_code == 201
    client.post(url, json={"date": "2026-12-15", "amount": 500000})
    after = client.get("/api/goals").json()[0]
    assert after["saved"] == 1500000 and after["percent"] == 37.5

    withdraw = client.post(url, json={"date": "2026-12-16", "amount": -200000})
    assert withdraw.status_code == 201
    assert client.get("/api/goals").json()[0]["saved"] == 1300000
    assert [c["amount"] for c in client.get(url).json()] == [-200000, 500000, 1000000]

    client.delete(f"{url}/{first.json()['id']}")
    assert client.get("/api/goals").json()[0]["saved"] == 300000


def test_goal_validations(client: TestClient) -> None:
    assert client.post("/api/goals", json={"name": "X", "target_amount": 0}).status_code == 422
    assert client.post("/api/goals", json={"name": "  ", "target_amount": 10}).status_code == 422
    goal = client.post("/api/goals", json={"name": "Meta", "target_amount": 1000}).json()
    url = f"/api/goals/{goal['id']}/contributions"
    assert client.post(url, json={"date": "2026-12-01", "amount": 0}).status_code == 422
    over = client.post(url, json={"date": "2026-12-01", "amount": -1})
    assert over.status_code == 422 and "retirar" in over.json()["detail"]
    assert (
        client.post(
            "/api/goals/999/contributions", json={"date": "2026-12-01", "amount": 5}
        ).status_code
        == 404
    )
    assert client.delete(f"{url}/999").status_code == 404


def test_goal_update_and_cascade_delete(client: TestClient) -> None:
    goal = client.post("/api/goals", json={"name": "Meta", "target_amount": 1000}).json()
    url = f"/api/goals/{goal['id']}"
    client.post(f"{url}/contributions", json={"date": "2026-12-01", "amount": 400})
    changed = client.patch(url, json={"target_amount": 800}).json()
    assert changed["percent"] == 50.0
    assert client.delete(url).status_code == 204
    assert client.get("/api/goals").json() == []
    assert client.get(f"{url}/contributions").status_code == 404


# --- Deudas: lógica ------------------------------------------------------------------------------
def _debt(**extra) -> Debt:
    data = {
        "id": 1,
        "kind": "owe",
        "person": "Ana",
        "amount": Decimal(1000),
        "date": dt.date(2026, 11, 1),
    }
    return Debt(**(data | extra))


def test_debt_status() -> None:
    assert debt_progress(_debt(), Decimal(0), TODAY).status == "open"
    paid = debt_progress(_debt(due_date=dt.date(2026, 11, 30)), Decimal(1000), TODAY)
    assert paid.status == "paid" and paid.pending == 0 and paid.days_to_due is None
    overdue = debt_progress(_debt(due_date=dt.date(2026, 12, 1)), Decimal(400), TODAY)
    assert (
        overdue.status == "overdue"
        and overdue.pending == Decimal(600)
        and overdue.days_to_due == -20
    )
    soon = debt_progress(_debt(due_date=dt.date(2026, 12, 24)), Decimal(0), TODAY)
    assert soon.status == "open" and soon.days_to_due == 3


# --- Deudas: API ---------------------------------------------------------------------------------
def test_debt_flow(client: TestClient) -> None:
    created = client.post(
        "/api/debts",
        json={
            "kind": "owed",
            "person": "Carlos",
            "description": "Préstamo",
            "amount": 500000,
            "date": "2026-12-01",
            "due_date": _in_days(20),
        },
    )
    assert created.status_code == 201
    debt = created.json()
    assert debt["pending"] == 500000 and debt["status"] == "open"

    url = f"/api/debts/{debt['id']}/payments"
    pay = client.post(url, json={"date": "2026-12-10", "amount": 200000})
    assert pay.status_code == 201
    assert client.get("/api/debts").json()[0]["pending"] == 300000
    assert client.post(url, json={"date": "2026-12-11", "amount": 300001}).status_code == 422
    client.post(url, json={"date": "2026-12-11", "amount": 300000})
    assert client.get("/api/debts").json()[0]["status"] == "paid"

    client.delete(f"{url}/{pay.json()['id']}")
    assert client.get("/api/debts").json()[0]["pending"] == 200000


def test_debt_validations(client: TestClient) -> None:
    base = {"kind": "owe", "person": "Ana", "amount": 100, "date": "2026-12-01"}
    assert client.post("/api/debts", json=base | {"kind": "otro"}).status_code == 422
    assert client.post("/api/debts", json=base | {"amount": 0}).status_code == 422
    assert client.post("/api/debts", json=base | {"due_date": "2026-11-01"}).status_code == 422
    debt = client.post("/api/debts", json=base).json()
    url = f"/api/debts/{debt['id']}"
    client.post(f"{url}/payments", json={"date": "2026-12-02", "amount": 60})
    lower = client.patch(url, json={"amount": 50})
    assert lower.status_code == 422 and "pagado" in lower.json()["detail"]
    assert client.get("/api/debts").json()[0]["amount"] == 100  # no quedó guardado
    assert client.patch(url, json={"amount": 80, "person": "Ana María"}).json()["pending"] == 20
    assert client.delete("/api/debts/999").status_code == 404
    assert client.delete(f"{url}/payments/999").status_code == 404


def test_deleting_a_debt_removes_its_payments(client: TestClient) -> None:
    debt = client.post(
        "/api/debts", json={"kind": "owe", "person": "Ana", "amount": 100, "date": "2026-12-01"}
    ).json()
    client.post(f"/api/debts/{debt['id']}/payments", json={"date": "2026-12-02", "amount": 10})
    assert client.delete(f"/api/debts/{debt['id']}").status_code == 204
    assert client.get("/api/debts").json() == []
