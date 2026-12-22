"""Lectura de tickets: del texto del OCR a un gasto propuesto."""

import datetime as dt
import io
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.services import ocr
from app.services.receipt_parser import find_amount, find_date, find_merchant, parse_receipt

TODAY = dt.date(2026, 12, 21)

SUPERMERCADO = """SUPERMERCADO STOCK S.A.
RUC: 80012345-6  Timbrado 12345678
Sucursal Centro  Tel: (021) 555-1234
Factura Nro 001-002-0045678
Fecha: 18/12/2026  Hora 19:42
Descripcion          Cant   Precio
LECHE ENTERA 1L        2    9.500
PAN LACTAL             1   12.300
ARROZ 1KG              3    8.900
SUBTOTAL                    58.000
DESCUENTO                   -3.000
IVA 10%                      5.000
TOTAL A PAGAR           55.000
EFECTIVO                   100.000
VUELTO                      45.000
Gracias por su compra
"""


def test_full_receipt() -> None:
    guess = parse_receipt(SUPERMERCADO, TODAY)
    assert guess.amount == Decimal(55000)
    assert guess.date == dt.date(2026, 12, 18)
    assert guess.merchant == "Supermercado Stock S.A"


def test_amount_prefers_total_line_over_other_numbers() -> None:
    lines = ["TOTAL 150.000", "VUELTO 50.000", "EFECTIVO 200.000"]
    assert find_amount(lines) == Decimal(150000)


def test_amount_with_decimals_and_currency_mark() -> None:
    assert find_amount(["Total: USD 1,234.50"]) == Decimal("1234.50")
    assert find_amount(["TOTAL Gs. 12.500,00"]) == Decimal("12500.00")


def test_amount_without_total_line_uses_biggest_plausible_number() -> None:
    lines = [
        "FARMACIA CATEDRAL",
        "RUC 80099988-7",
        "Paracetamol 8.500",
        "Ibuprofeno 14.000",
        "Tel 0981123456",
    ]
    assert find_amount(lines) == Decimal(14000)


def test_amount_ignores_long_codes() -> None:
    assert find_amount(["Codigo 7891000100103", "TOTAL 7.000"]) == Decimal(7000)
    assert find_amount(["Codigo 7891000100103"]) is None


def test_amount_not_found() -> None:
    assert find_amount(["hola", "sin numeros"]) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Fecha 05/12/2026", dt.date(2026, 12, 5)),
        ("05-12-26", dt.date(2026, 12, 5)),
        ("2026-11-30 21:15", dt.date(2026, 11, 30)),
        ("emitido el 05.12.2026", dt.date(2026, 12, 5)),
        ("Fecha 25/12/2026", None),  # futura
        ("Fecha 05/12/2019", None),  # muy vieja
        ("Fecha 99/99/2026", None),
        ("sin fecha", None),
    ],
)
def test_dates(text: str, expected: dt.date | None) -> None:
    assert find_date(text, TODAY) == expected


def test_first_valid_date_wins() -> None:
    assert find_date("Venc. 30/12/2026\nEmision 10/12/2026", TODAY) == dt.date(2026, 12, 10)


def test_merchant_skips_identification_lines() -> None:
    assert find_merchant(["RUC 800123-4", "Tel 021", "panaderia la espiga", "Total 5.000"]) == (
        "panaderia la espiga"
    )
    assert find_merchant(["12345", "---", "Total 1.000"]) == ""


# --- Endpoint ------------------------------------------------------------------------------------
def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(out, format="PNG")
    return out.getvalue()


@pytest.fixture
def fake_ocr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ocr, "is_available", lambda: True)
    monkeypatch.setattr(ocr, "read_text", lambda _: SUPERMERCADO)


def test_scan_returns_a_proposal(client: TestClient, category_id: int, fake_ocr: None) -> None:
    client.post(
        "/api/expenses",
        json={
            "amount": 40000,
            "date": "2026-11-01",
            "description": "Supermercado Stock S.A",
            "category_id": category_id,
        },
    )
    response = client.post(
        "/api/receipts/scan", files={"file": ("ticket.png", _png(), "image/png")}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["amount"] == 55000
    assert body["description"] == "Supermercado Stock S.A"
    assert body["category_id"] == category_id  # la del último gasto con ese comercio
    assert body["date"] and body["found"] == {"amount": True, "date": True, "merchant": True}


def test_scan_rejects_non_images(client: TestClient) -> None:
    response = client.post("/api/receipts/scan", files={"file": ("x.txt", b"hola", "text/plain")})
    assert response.status_code == 415


def test_scan_rejects_huge_files(client: TestClient) -> None:
    big = b"0" * (9 * 1024 * 1024)
    response = client.post("/api/receipts/scan", files={"file": ("x.png", big, "image/png")})
    assert response.status_code == 413


def test_scan_unavailable_returns_503(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ocr, "is_available", lambda: False)
    response = client.post("/api/receipts/scan", files={"file": ("t.png", _png(), "image/png")})
    assert response.status_code == 503


def test_scan_unreadable_image_is_a_422(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ocr, "is_available", lambda: True)
    response = client.post(
        "/api/receipts/scan", files={"file": ("t.png", b"no soy una imagen", "image/png")}
    )
    assert response.status_code == 422


def test_scan_requires_login(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import get_settings

    monkeypatch.setenv("AUTH_PASSWORD", "clave-larga-123")
    get_settings.cache_clear()
    try:
        response = client.post("/api/receipts/scan", files={"file": ("t.png", _png(), "image/png")})
        assert response.status_code == 401
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
