"""Informe mensual en PDF."""

from fastapi.testclient import TestClient


def _load(client: TestClient, category_id: int) -> None:
    for amount, description in ((1500000, "Alquiler"), (250000, "Super <b>& más</b> ñandú 🍕")):
        client.post(
            "/api/expenses",
            json={
                "amount": amount,
                "date": "2026-12-05",
                "description": description,
                "category_id": category_id,
            },
        )
    client.post(
        "/api/incomes", json={"amount": 5000000, "date": "2026-12-01", "description": "Sueldo"}
    )
    client.put(f"/api/budgets/{category_id}", json={"amount": 1600000})


def test_monthly_pdf_is_a_pdf_with_download_name(client: TestClient, category_id: int) -> None:
    _load(client, category_id)
    response = client.get("/api/reports/monthly.pdf", params={"month": "2026-12"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert 'filename="informe-2026-12.pdf"' in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF-")
    assert len(response.content) > 2000


def test_monthly_pdf_for_an_empty_month(client: TestClient) -> None:
    response = client.get("/api/reports/monthly.pdf", params={"month": "2030-01"})
    assert response.status_code == 200 and response.content.startswith(b"%PDF-")


def test_monthly_pdf_rejects_invalid_month(client: TestClient) -> None:
    assert client.get("/api/reports/monthly.pdf", params={"month": "2026-13"}).status_code == 422
