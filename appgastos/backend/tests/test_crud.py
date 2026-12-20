from fastapi.testclient import TestClient


def test_default_categories_exist(client: TestClient) -> None:
    names = {c["name"] for c in client.get("/api/categories").json()}
    assert {"Vivienda", "Supermercado", "Servicios"} <= names


def test_category_crud(client: TestClient) -> None:
    created = client.post("/api/categories", json={"name": " Mascotas ", "color": "#123456"})
    assert created.status_code == 201
    category = created.json()
    assert category["name"] == "Mascotas"

    duplicated = client.post("/api/categories", json={"name": "Mascotas"})
    assert duplicated.status_code == 409

    updated = client.patch(f"/api/categories/{category['id']}", json={"color": "#abcdef"})
    assert updated.json()["color"] == "#abcdef"

    assert client.delete(f"/api/categories/{category['id']}").status_code == 204


def test_category_invalid_color(client: TestClient) -> None:
    assert client.post("/api/categories", json={"name": "X", "color": "rojo"}).status_code == 422


def test_cannot_delete_category_in_use(client: TestClient, category_id: int) -> None:
    client.post(
        "/api/expenses",
        json={"amount": 1000, "date": "2026-05-01", "description": "x", "category_id": category_id},
    )
    response = client.delete(f"/api/categories/{category_id}")
    assert response.status_code == 409


def test_expense_crud_and_filters(client: TestClient, category_id: int) -> None:
    payload = {
        "amount": 150000,
        "date": "2026-05-10",
        "description": "Supermercado",
        "category_id": category_id,
        "is_recurring": False,
    }
    created = client.post("/api/expenses", json=payload)
    assert created.status_code == 201
    expense = created.json()
    assert expense["amount"] == 150000

    client.post("/api/expenses", json={**payload, "date": "2026-06-01", "is_recurring": True})

    assert len(client.get("/api/expenses", params={"month": "2026-05"}).json()) == 1
    assert len(client.get("/api/expenses", params={"is_recurring": True}).json()) == 1
    assert len(client.get("/api/expenses").json()) == 2

    updated = client.patch(f"/api/expenses/{expense['id']}", json={"amount": 200000})
    assert updated.json()["amount"] == 200000

    assert client.delete(f"/api/expenses/{expense['id']}").status_code == 204
    assert client.delete(f"/api/expenses/{expense['id']}").status_code == 404


def test_expense_validation(client: TestClient, category_id: int) -> None:
    base = {"amount": 100, "date": "2026-05-10", "description": "x", "category_id": category_id}
    assert client.post("/api/expenses", json={**base, "amount": 0}).status_code == 422
    assert client.post("/api/expenses", json={**base, "category_id": 9999}).status_code == 422
    assert client.get("/api/expenses", params={"month": "2026-13"}).status_code == 422


def test_copy_recurring_expenses_without_duplicates(client: TestClient, category_id: int) -> None:
    client.post(
        "/api/expenses",
        json={
            "amount": 3000000,
            "date": "2026-01-31",
            "description": "Alquiler",
            "category_id": category_id,
            "is_recurring": True,
        },
    )
    client.post(
        "/api/expenses",
        json={
            "amount": 50000,
            "date": "2026-01-15",
            "description": "Cine",
            "category_id": category_id,
        },
    )
    first = client.post("/api/expenses/copy-recurring", params={"month": "2026-02"}).json()
    assert len(first) == 1
    assert first[0]["date"] == "2026-02-28"
    assert first[0]["description"] == "Alquiler"

    second = client.post("/api/expenses/copy-recurring", params={"month": "2026-02"}).json()
    assert second == []


def test_income_crud_and_copy(client: TestClient) -> None:
    created = client.post(
        "/api/incomes",
        json={"amount": 9500000, "date": "2026-03-01", "description": "Salario"},
    )
    assert created.status_code == 201
    assert created.json()["is_recurring"] is True

    copied = client.post("/api/incomes/copy-recurring", params={"month": "2026-04"}).json()
    assert [i["description"] for i in copied] == ["Salario"]
    assert len(client.get("/api/incomes", params={"month": "2026-04"}).json()) == 1


def test_config(client: TestClient) -> None:
    assert client.get("/api/config").json()["currency_code"] == "PYG"
