"""Copia con revisión, sugerencias, exportación, categorías de ingresos y reasignación."""

from fastapi.testclient import TestClient


def _expense(client: TestClient, category_id: int, **extra) -> dict:
    payload = {
        "amount": 100000,
        "date": "2026-04-05",
        "description": "Alquiler",
        "category_id": category_id,
        "is_recurring": True,
        **extra,
    }
    response = client.post("/api/expenses", json=payload)
    assert response.status_code == 201
    return response.json()


def _income(client: TestClient, **extra) -> dict:
    payload = {
        "amount": 9000000,
        "date": "2026-04-01",
        "description": "Salario",
        "is_recurring": True,
        **extra,
    }
    response = client.post("/api/incomes", json=payload)
    assert response.status_code == 201
    return response.json()


# --- Copiar frecuentes con revisión -------------------------------------------------------------
def test_copy_recurring_preview_and_selection(client: TestClient, category_id: int) -> None:
    rent = _expense(client, category_id)
    water = _expense(client, category_id, description="Agua", amount=50000, date="2026-04-30")
    _expense(client, category_id, description="Comida", is_recurring=False)

    preview = client.get("/api/expenses/copy-recurring", params={"month": "2026-05"}).json()
    assert [c["description"] for c in preview] == ["Alquiler", "Agua"]
    assert preview[0]["date"] == "2026-05-05"
    assert preview[1]["date"] == "2026-05-30"
    assert client.get("/api/expenses", params={"month": "2026-05"}).json() == []

    # Solo se copia lo elegido, con el monto corregido.
    created = client.post(
        "/api/expenses/copy-recurring",
        params={"month": "2026-05"},
        json={"items": [{"source_id": rent["id"], "amount": 120000}]},
    ).json()
    assert [(e["description"], e["amount"]) for e in created] == [("Alquiler", 120000)]

    # Lo ya copiado no vuelve a aparecer.
    preview = client.get("/api/expenses/copy-recurring", params={"month": "2026-05"}).json()
    assert [c["source_id"] for c in preview] == [water["id"]]


def test_copy_recurring_without_body_copies_everything(
    client: TestClient, category_id: int
) -> None:
    _expense(client, category_id)
    _expense(client, category_id, description="Agua")
    created = client.post("/api/expenses/copy-recurring", params={"month": "2026-05"}).json()
    assert len(created) == 2


def test_copy_recurring_rejects_invalid_amount(client: TestClient, category_id: int) -> None:
    rent = _expense(client, category_id)
    response = client.post(
        "/api/expenses/copy-recurring",
        params={"month": "2026-05"},
        json={"items": [{"source_id": rent["id"], "amount": 0}]},
    )
    assert response.status_code == 422


def test_copy_recurring_incomes_with_selection(client: TestClient, income_category_id: int) -> None:
    salary = _income(client, category_id=income_category_id)
    _income(client, description="Alquiler cobrado", amount=2000000)

    preview = client.get("/api/incomes/copy-recurring", params={"month": "2026-05"}).json()
    assert [c["description"] for c in preview] == ["Salario", "Alquiler cobrado"]
    assert preview[0]["category_id"] == income_category_id

    created = client.post(
        "/api/incomes/copy-recurring",
        params={"month": "2026-05"},
        json={"items": [{"source_id": salary["id"], "amount": 9500000}]},
    ).json()
    assert [(i["amount"], i["category_id"]) for i in created] == [(9500000, income_category_id)]


# --- Sugerencias ----------------------------------------------------------------------------------
def test_expense_suggestions(client: TestClient, category_id: int) -> None:
    other = client.post("/api/categories", json={"name": "Mascotas"}).json()["id"]
    _expense(client, category_id, description="Supermercado", date="2026-03-01", amount=100)
    _expense(client, other, description="supermercado", date="2026-04-01", amount=200)
    _expense(client, category_id, description="Veterinaria", date="2026-04-02", amount=300)
    _expense(client, other, description="Super_100%", date="2026-04-03", amount=400)

    found = client.get("/api/expenses/suggestions", params={"q": "SUPER"}).json()
    assert [s["description"] for s in found] == ["supermercado", "Super_100%"]
    # Se usa el movimiento más reciente de cada descripción.
    assert (found[0]["category_id"], found[0]["amount"], found[0]["uses"]) == (other, 200, 2)

    # Los comodines de LIKE se buscan tal cual.
    assert [
        s["description"]
        for s in client.get("/api/expenses/suggestions", params={"q": "_100%"}).json()
    ] == ["Super_100%"]
    assert client.get("/api/expenses/suggestions", params={"q": "zzz"}).json() == []

    everything = client.get("/api/expenses/suggestions", params={"limit": 2}).json()
    assert [s["description"] for s in everything] == ["supermercado", "Super_100%"]


def test_income_suggestions(client: TestClient, income_category_id: int) -> None:
    _income(client, category_id=income_category_id)
    found = client.get("/api/incomes/suggestions", params={"q": "sal"}).json()
    assert [(s["description"], s["category_id"]) for s in found] == [
        ("Salario", income_category_id)
    ]


# --- Exportar -------------------------------------------------------------------------------------
def test_export_expenses_csv(client: TestClient, category_id: int) -> None:
    _expense(client, category_id, description="=SUMA(A1)", amount=1500.5, date="2026-04-10")
    _expense(client, category_id, description='Café; con "comillas"', date="2026-05-01")
    _expense(client, category_id, description="Fuera de rango", date="2026-07-01")

    response = client.get(
        "/api/expenses/export", params={"start": "2026-04-01", "end": "2026-05-31"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "gastos_2026-04-01_2026-05-31.csv" in response.headers["content-disposition"]
    text = response.content.decode("utf-8")
    assert text.startswith(
        "\ufeffFecha;Descripción;Categoría;Etiquetas;Cuenta;Tipo;Monto;Moneda;Cotización;"
        "Monto en PYG\r\n"
    )
    lines = text.split("\r\n")
    assert "2026-04-10;'=SUMA(A1);" in lines[1]
    assert lines[1].endswith(";Frecuente;1500,50;PYG;1;1500,50")
    assert '"Café; con ""comillas"""' in lines[2]
    assert lines[2].endswith(";100000;PYG;1;100000")
    assert "Fuera de rango" not in text

    assert "gastos.csv" in client.get("/api/expenses/export").headers["content-disposition"]
    invalid = client.get(
        "/api/expenses/export", params={"start": "2026-06-01", "end": "2026-05-01"}
    )
    assert invalid.status_code == 422


def test_export_incomes_csv(client: TestClient, income_category_id: int) -> None:
    name = next(
        c["name"]
        for c in client.get("/api/income-categories").json()
        if c["id"] == income_category_id
    )
    _income(client, category_id=income_category_id)
    _income(client, description="Venta", is_recurring=False, date="2026-04-02")
    text = client.get("/api/incomes/export").content.decode("utf-8")
    lines = text.split("\r\n")
    assert lines[1] == f"2026-04-01;Salario;{name};;Fijo;9000000;PYG;1;9000000"
    assert lines[2] == "2026-04-02;Venta;;;Extra;9000000;PYG;1;9000000"


# --- Reasignar al eliminar una categoría ----------------------------------------------------------
def test_categories_list_has_usage(client: TestClient, category_id: int) -> None:
    _expense(client, category_id)
    _expense(client, category_id, description="Otro")
    usage = {c["id"]: c["usage_count"] for c in client.get("/api/categories").json()}
    assert usage[category_id] == 2
    assert sorted(set(usage.values())) == [0, 2]


def test_delete_category_reassigning_expenses(client: TestClient, category_id: int) -> None:
    target = client.post("/api/categories", json={"name": "Destino"}).json()["id"]
    expense = _expense(client, category_id)

    assert client.delete(f"/api/categories/{category_id}").status_code == 409
    for invalid in (category_id, 99999):
        response = client.delete(f"/api/categories/{category_id}", params={"reassign_to": invalid})
        assert response.status_code == 422

    assert (
        client.delete(f"/api/categories/{category_id}", params={"reassign_to": target}).status_code
        == 204
    )
    moved = client.get("/api/expenses", params={"month": "2026-04"}).json()
    assert [(e["id"], e["category_id"]) for e in moved] == [(expense["id"], target)]
    assert category_id not in {c["id"] for c in client.get("/api/categories").json()}


# --- Categorías de ingresos -----------------------------------------------------------------------
def test_default_income_categories(client: TestClient) -> None:
    names = {c["name"] for c in client.get("/api/income-categories").json()}
    assert {"Salario", "Freelance"} <= names


def test_income_category_crud_and_assignment(client: TestClient, income_category_id: int) -> None:
    created = client.post("/api/income-categories", json={"name": "Ventas", "color": "#112233"})
    assert created.status_code == 201
    assert client.post("/api/income-categories", json={"name": "Ventas"}).status_code == 409
    new_id = created.json()["id"]
    assert (
        client.patch(f"/api/income-categories/{new_id}", json={"name": "Ventas web"}).json()["name"]
        == "Ventas web"
    )

    income = _income(client, category_id=new_id)
    assert income["category_id"] == new_id
    assert client.post("/api/incomes", json={**income, "category_id": 99999}).status_code == 422

    # Se puede quitar la categoría con null y volver a ponerla.
    cleared = client.patch(f"/api/incomes/{income['id']}", json={"category_id": None}).json()
    assert cleared["category_id"] is None
    assert (
        client.patch(f"/api/incomes/{income['id']}", json={"category_id": 99999}).status_code == 422
    )


def test_delete_income_category(client: TestClient, income_category_id: int) -> None:
    other = client.post("/api/income-categories", json={"name": "Otra"}).json()["id"]
    first = _income(client, category_id=income_category_id)
    second = _income(client, category_id=other, description="Venta")

    assert client.delete(f"/api/income-categories/{income_category_id}").status_code == 409
    both = client.delete(
        f"/api/income-categories/{income_category_id}", params={"reassign_to": other, "clear": True}
    )
    assert both.status_code == 422

    response = client.delete(
        f"/api/income-categories/{income_category_id}", params={"reassign_to": other}
    )
    assert response.status_code == 204
    incomes = {i["id"]: i["category_id"] for i in client.get("/api/incomes").json()}
    assert incomes == {first["id"]: other, second["id"]: other}

    assert (
        client.delete(f"/api/income-categories/{other}", params={"clear": True}).status_code == 204
    )
    incomes = {i["id"]: i["category_id"] for i in client.get("/api/incomes").json()}
    assert incomes == {first["id"]: None, second["id"]: None}
    assert client.delete(f"/api/income-categories/{other}").status_code == 404
