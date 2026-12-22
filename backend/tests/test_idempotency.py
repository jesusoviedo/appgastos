from fastapi.testclient import TestClient

KEY = {"Idempotency-Key": "0b1f6d3e-aaaa-4bbb-8ccc-123456789abc"}


def _expense(category_id: int, **extra) -> dict:
    return {
        "amount": 5000,
        "date": "2026-12-10",
        "description": "Café",
        "category_id": category_id,
    } | extra


def test_expense_with_same_key_is_created_once(client: TestClient, category_id: int):
    first = client.post("/api/expenses", json=_expense(category_id), headers=KEY)
    second = client.post("/api/expenses", json=_expense(category_id), headers=KEY)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert len(client.get("/api/expenses", params={"month": "2026-12"}).json()) == 1


def test_expense_without_key_is_never_deduplicated(client: TestClient, category_id: int):
    client.post("/api/expenses", json=_expense(category_id))
    client.post("/api/expenses", json=_expense(category_id))
    assert len(client.get("/api/expenses", params={"month": "2026-12"}).json()) == 2


def test_different_keys_create_different_expenses(client: TestClient, category_id: int):
    client.post("/api/expenses", json=_expense(category_id), headers=KEY)
    other = {"Idempotency-Key": "otra-clave-distinta"}
    client.post("/api/expenses", json=_expense(category_id), headers=other)
    assert len(client.get("/api/expenses", params={"month": "2026-12"}).json()) == 2


def test_income_with_same_key_is_created_once(client: TestClient):
    body = {"amount": 3000000, "date": "2026-12-01", "description": "Sueldo"}
    first = client.post("/api/incomes", json=body, headers=KEY)
    second = client.post("/api/incomes", json=body, headers=KEY)
    assert first.json()["id"] == second.json()["id"]
    assert len(client.get("/api/incomes", params={"month": "2026-12"}).json()) == 1


def test_key_is_not_exposed_in_responses(client: TestClient, category_id: int):
    created = client.post("/api/expenses", json=_expense(category_id), headers=KEY).json()
    assert "client_id" not in created


def test_too_short_key_is_rejected(client: TestClient, category_id: int):
    response = client.post(
        "/api/expenses", json=_expense(category_id), headers={"Idempotency-Key": "abc"}
    )
    assert response.status_code == 422
