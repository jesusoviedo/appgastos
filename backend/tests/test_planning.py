"""Presupuestos, cuentas, etiquetas, cuotas, monedas e importación."""

import datetime as dt

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Expense

MONTH = "2026-05"


def _expense(client: TestClient, category_id: int, **extra) -> dict:
    body = {
        "amount": 100_000,
        "date": "2026-05-10",
        "description": "Compra",
        "category_id": category_id,
        "is_recurring": False,
    } | extra
    response = client.post("/api/expenses", json=body)
    assert response.status_code == 201, response.text
    return response.json()


# --- Presupuestos ---------------------------------------------------------------------------
def test_budget_status_levels(client: TestClient, category_id: int) -> None:
    other = client.get("/api/categories").json()[1]["id"]
    assert client.put(f"/api/budgets/{category_id}", json={"amount": 1_000_000}).status_code == 200
    client.put(f"/api/budgets/{other}", json={"amount": 100_000})
    _expense(client, category_id, amount=500_000)
    _expense(client, other, amount=100_000)

    status = client.get("/api/budgets/status", params={"month": MONTH}).json()
    items = {i["category_id"]: i for i in status["items"]}
    assert items[category_id]["level"] == "ok"
    assert items[category_id]["pct"] == 50
    assert items[category_id]["remaining"] == 500_000
    assert items[other]["level"] == "over"
    assert status["total_limit"] == 1_100_000
    assert status["total_spent"] == 600_000

    _expense(client, category_id, amount=350_000)
    status = client.get("/api/budgets/status", params={"month": MONTH}).json()
    assert {i["category_id"]: i for i in status["items"]}[category_id]["level"] == "warning"


def test_budget_unbudgeted_and_replace_and_delete(client: TestClient, category_id: int) -> None:
    _expense(client, category_id, amount=70_000)
    status = client.get("/api/budgets/status", params={"month": MONTH}).json()
    assert status["items"] == []
    assert status["unbudgeted_spent"] == 70_000

    client.put(f"/api/budgets/{category_id}", json={"amount": 10})
    client.put(f"/api/budgets/{category_id}", json={"amount": 200_000})
    assert [b["amount"] for b in client.get("/api/budgets").json()] == [200_000]
    assert client.delete(f"/api/budgets/{category_id}").status_code == 204
    assert client.get("/api/budgets").json() == []
    assert client.put("/api/budgets/9999", json={"amount": 1}).status_code == 404
    assert client.put(f"/api/budgets/{category_id}", json={"amount": 0}).status_code == 422


# --- Cuentas y transferencias ---------------------------------------------------------------
def _account(client: TestClient, name: str, initial: int = 0) -> int:
    response = client.post(
        "/api/accounts", json={"name": name, "kind": "bank", "initial_balance": initial}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_account_balances_and_transfers(client: TestClient, category_id: int) -> None:
    cash = _account(client, "Efectivo", 100_000)
    bank = _account(client, "Banco", 0)
    _expense(client, category_id, amount=30_000, account_id=cash)
    client.post(
        "/api/incomes",
        json={"amount": 500_000, "date": "2026-05-01", "description": "Sueldo", "account_id": bank},
    )
    transfer = client.post(
        "/api/transfers",
        json={
            "date": "2026-05-02",
            "amount": 200_000,
            "from_account_id": bank,
            "to_account_id": cash,
        },
    )
    assert transfer.status_code == 201, transfer.text

    balances = {a["id"]: a["balance"] for a in client.get("/api/accounts").json()}
    assert balances[cash] == 100_000 - 30_000 + 200_000
    assert balances[bank] == 500_000 - 200_000

    same = client.post(
        "/api/transfers",
        json={"date": "2026-05-02", "amount": 1, "from_account_id": cash, "to_account_id": cash},
    )
    assert same.status_code == 422
    assert len(client.get("/api/transfers", params={"month": MONTH}).json()) == 1
    assert client.get("/api/transfers", params={"month": "2026-06"}).json() == []


def test_account_validation_and_delete_rules(client: TestClient, category_id: int) -> None:
    bad_kind = client.post("/api/accounts", json={"name": "X", "kind": "oro"})
    assert bad_kind.status_code == 422
    first = _account(client, "Una")
    second = _account(client, "Otra")
    _expense(client, category_id, account_id=first)

    assert client.delete(f"/api/accounts/{first}").status_code == 409
    assert client.delete(f"/api/accounts/{first}", params={"reassign_to": first}).status_code == 422
    assert (
        client.delete(f"/api/accounts/{first}", params={"reassign_to": second}).status_code == 204
    )
    assert client.get("/api/accounts").json()[0]["usage_count"] == 1

    transfer = client.post(
        "/api/transfers",
        json={
            "date": "2026-05-02",
            "amount": 5,
            "from_account_id": second,
            "to_account_id": _account(client, "Tercera"),
        },
    ).json()
    assert client.delete(f"/api/accounts/{second}", params={"clear": True}).status_code == 409
    client.delete(f"/api/transfers/{transfer['id']}")
    assert client.delete(f"/api/accounts/{second}", params={"clear": True}).status_code == 204
    expenses = client.get("/api/expenses", params={"month": MONTH}).json()
    assert expenses[0]["account_id"] is None


def test_expense_rejects_unknown_account(client: TestClient, category_id: int) -> None:
    response = client.post(
        "/api/expenses",
        json={
            "amount": 1,
            "date": "2026-05-10",
            "description": "x",
            "category_id": category_id,
            "account_id": 999,
        },
    )
    assert response.status_code == 422


# --- Etiquetas ------------------------------------------------------------------------------
def test_tags_create_filter_rename_delete(client: TestClient, category_id: int) -> None:
    other = client.get("/api/categories").json()[1]["id"]
    first = _expense(client, category_id, amount=10_000, tags=["Viaje", "viaje ", "Playa"])
    assert sorted(t["name"] for t in first["tags"]) == ["Playa", "Viaje"]
    _expense(client, other, amount=20_000, tags=["VIAJE"], date="2026-06-02")
    _expense(client, other, amount=5_000)

    tags = {t["name"]: t for t in client.get("/api/tags").json()}
    assert tags["Viaje"]["expense_count"] == 2
    assert tags["Viaje"]["total"] == 30_000
    tag_id = tags["Viaje"]["id"]

    detail = client.get(f"/api/tags/{tag_id}").json()
    assert detail["by_month"] == {"2026-05": 10_000, "2026-06": 20_000}
    assert {c["total"] for c in detail["by_category"]} == {10_000, 20_000}

    found = client.get("/api/expenses", params={"tag_id": tag_id}).json()
    assert len(found) == 2

    assert client.patch(f"/api/tags/{tag_id}", json={"name": "Playa"}).status_code == 409
    renamed = client.patch(f"/api/tags/{tag_id}", json={"name": "Vacaciones"})
    assert renamed.json()["name"] == "Vacaciones"

    updated = client.patch(f"/api/expenses/{first['id']}", json={"tags": []}).json()
    assert updated["tags"] == []
    assert client.delete(f"/api/tags/{tag_id}").status_code == 204
    assert client.get("/api/expenses", params={"tag_id": tag_id}).json() == []


# --- Monedas --------------------------------------------------------------------------------
def test_foreign_currency_validation_and_reports(client: TestClient, category_id: int) -> None:
    config = client.get("/api/config").json()
    assert config["extra_currencies"] == ["USD"]

    missing_rate = client.post(
        "/api/expenses",
        json={
            "amount": 10,
            "date": "2026-05-10",
            "description": "x",
            "category_id": category_id,
            "currency": "USD",
        },
    )
    assert missing_rate.status_code == 422
    unknown = _expense_raw(client, category_id, currency="EUR", exchange_rate=8000)
    assert unknown.status_code == 422

    _expense(client, category_id, amount=10, currency="USD", exchange_rate=7500)
    _expense(client, category_id, amount=100_000)
    # la moneda principal no guarda cotización
    main = _expense(
        client, category_id, amount=1, currency=config["currency_code"], exchange_rate=3
    )
    assert main["currency"] is None and main["exchange_rate"] is None

    report = client.get("/api/reports/monthly", params={"month": MONTH}).json()
    assert report["totals"]["expense"] == 175_001
    client.post(
        "/api/incomes",
        json={
            "amount": 1000,
            "date": "2026-05-01",
            "description": "Cliente",
            "currency": "USD",
            "exchange_rate": 7400,
        },
    )
    report = client.get("/api/reports/monthly", params={"month": MONTH}).json()
    assert report["totals"]["income"] == 7_400_000

    currencies = client.get("/api/currencies").json()
    assert currencies == [{"code": "USD", "last_rate": 7500}]
    csv = client.get("/api/expenses/export", params={"start": "2026-05-01", "end": "2026-05-31"})
    assert "USD;7500" in csv.content.decode("utf-8")


def _expense_raw(client: TestClient, category_id: int, **extra):
    body = {
        "amount": 10,
        "date": "2026-05-10",
        "description": "x",
        "category_id": category_id,
    } | extra
    return client.post("/api/expenses", json=body)


# --- Cuotas ---------------------------------------------------------------------------------
def test_installment_plan_creates_monthly_expenses(client: TestClient, category_id: int) -> None:
    response = client.post(
        "/api/installments",
        json={
            "description": "Heladera",
            "total_amount": 1_000_000,
            "count": 3,
            "start_date": "2026-01-31",
            "category_id": category_id,
            "tags": ["Hogar"],
        },
    )
    assert response.status_code == 201, response.text
    plan = response.json()
    items = plan["installments"]
    assert [i["date"] for i in items] == ["2026-01-31", "2026-02-28", "2026-03-31"]
    assert sum(i["amount"] for i in items) == 1_000_000
    assert items[0]["amount"] == 333_333 and items[2]["amount"] == 333_334
    assert items[1]["description"] == "Heladera (cuota 2/3)"
    assert items[0]["tags"][0]["name"] == "Hogar"
    assert items[0]["installment_plan_id"] == plan["id"]

    listed = client.get("/api/installments").json()
    assert len(listed) == 1 and listed[0]["paid"] == 3 and listed[0]["remaining_amount"] == 0
    assert client.get(f"/api/installments/{plan['id']}").json()["count"] == 3


def test_installment_delete_pending_keeps_paid(
    client: TestClient, category_id: int, session: Session
) -> None:
    start = dt.date.today().replace(day=1) - dt.timedelta(days=40)
    plan = client.post(
        "/api/installments",
        json={
            "description": "TV",
            "total_amount": 600_000,
            "count": 6,
            "start_date": start.isoformat(),
            "category_id": category_id,
        },
    ).json()
    assert 0 < plan["paid"] < 6
    paid = plan["paid"]
    assert plan["next_date"] is not None
    assert plan["remaining_amount"] == 100_000 * (6 - paid)

    assert (
        client.delete(f"/api/installments/{plan['id']}", params={"scope": "pending"}).status_code
        == 204
    )
    left = session.exec(Expense.__table__.select()).all()
    assert len(left) == paid
    assert client.get(f"/api/installments/{plan['id']}").status_code == 200
    assert client.delete(f"/api/installments/{plan['id']}").status_code == 204
    assert client.get(f"/api/installments/{plan['id']}").status_code == 404
    assert client.get("/api/expenses", params={"month": start.strftime("%Y-%m")}).json() == []


def test_installment_validation(client: TestClient, category_id: int) -> None:
    base = {
        "description": "x",
        "total_amount": 1000,
        "count": 3,
        "start_date": "2026-01-10",
        "category_id": category_id,
    }
    assert client.post("/api/installments", json=base | {"count": 1}).status_code == 422
    assert client.post("/api/installments", json=base | {"category_id": 999}).status_code == 422
    assert client.post("/api/installments", json=base | {"total_amount": 2}).status_code == 422


def test_installments_feed_projection(client: TestClient, category_id: int) -> None:
    for month in ("01", "02", "03"):
        _expense(client, category_id, amount=100_000, date=f"2026-{month}-10")
    client.post(
        "/api/installments",
        json={
            "description": "Notebook",
            "total_amount": 900_000,
            "count": 3,
            "start_date": "2026-04-05",
            "category_id": category_id,
        },
    )
    result = client.get("/api/reports/projection", params={"months": 4, "start": "2026-04"}).json()
    forecast = result["forecast"]
    assert [f["installments"] for f in forecast] == [300_000, 300_000, 300_000, 0]
    assert forecast[0]["expense"] >= 300_000
    assert all(f["expense"] >= f["installments"] for f in forecast)


# --- Importación ----------------------------------------------------------------------------
def test_import_preview_flags_duplicates_and_suggests_category(
    client: TestClient, category_id: int
) -> None:
    _expense(client, category_id, amount=45_000, date="2026-05-10", description="Biggie")
    client.post(
        "/api/incomes",
        json={"amount": 9, "date": "2026-05-10", "description": "Cliente"},
    )
    rows = [
        {"kind": "expense", "date": "2026-05-10", "description": " biggie ", "amount": 45_000},
        {"kind": "expense", "date": "2026-05-10", "description": "Otro lugar", "amount": 45_000},
        {"kind": "expense", "date": "2026-05-11", "description": "Biggie", "amount": 12_000},
        {"kind": "income", "date": "2026-05-10", "description": "Cliente", "amount": 9},
        {"kind": "income", "date": "2026-05-10", "description": "Cliente", "amount": 10},
    ]
    result = client.post("/api/import/preview", json={"rows": rows}).json()
    assert [r["duplicate"] for r in result] == ["exact", "similar", None, "exact", None]
    assert result[0]["category_id"] == category_id
    assert result[1]["category_id"] is None
    assert result[2]["category_id"] == category_id
    assert client.post("/api/import/preview", json={"rows": []}).json() == []


def test_import_commit_is_atomic(client: TestClient, category_id: int) -> None:
    account = _account(client, "Banco")
    rows = [
        {
            "kind": "expense",
            "date": "2026-05-10",
            "description": "A",
            "amount": 1000,
            "category_id": category_id,
        },
        {"kind": "income", "date": "2026-05-11", "description": "B", "amount": 2000},
    ]
    done = client.post("/api/import/commit", json={"rows": rows, "account_id": account})
    assert done.status_code == 201
    assert done.json() == {"expenses": 1, "incomes": 1}
    assert client.get("/api/expenses", params={"month": MONTH}).json()[0]["account_id"] == account

    broken = [*rows, {"kind": "expense", "date": "2026-05-12", "description": "C", "amount": 5}]
    failed = client.post("/api/import/commit", json={"rows": broken})
    assert failed.status_code == 422
    assert "Fila 3" in failed.json()["detail"]
    assert len(client.get("/api/expenses", params={"month": MONTH}).json()) == 1
    assert len(client.get("/api/incomes", params={"month": MONTH}).json()) == 1
    bad_account = client.post("/api/import/commit", json={"rows": rows, "account_id": 999})
    assert bad_account.status_code == 422
