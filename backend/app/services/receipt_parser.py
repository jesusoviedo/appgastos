"""De un texto de ticket (leído por OCR) a un monto, una fecha y un comercio probables.

Es una estimación: el OCR se equivoca, así que el resultado siempre se muestra para confirmar.
"""

import datetime as dt
import re
from dataclasses import dataclass
from decimal import Decimal

from app.services.chat_entry import normalize, parse_amount, parse_date

NUMBER_RE = re.compile(r"\d[\d.,]*\d|\d")
DATE_RE = re.compile(
    r"(?<![\d/.-])(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4})(?![\d/.-])"
)
# Líneas que traen el total a pagar.
TOTAL_WORDS = ("total", "a pagar", "importe", "monto")
# Líneas con números que no son el total.
NOT_TOTAL_WORDS = (
    "subtotal", "sub total", "iva", "exent", "gravad", "descuento", "vuelto", "cambio",
    "recibido", "efectivo", "tarjeta", "ahorro", "puntos", "cantidad", "cant", "precio",
)  # fmt: skip
# Líneas de identificación del comercio o del documento: de ahí no sale ni el monto ni el nombre.
ID_WORDS = (
    "ruc", "r.u.c", "timbrado", "tel", "factura", "ticket", "nro", "num", "caja", "fecha",
    "hora", "cliente", "cajero", "direccion", "sucursal", "www", "http", "@", "gracias",
)  # fmt: skip
MAX_AMOUNT = Decimal(99_999_999_999)


@dataclass
class ReceiptGuess:
    amount: Decimal | None
    date: dt.date | None
    merchant: str


def _has(line: str, words: tuple[str, ...]) -> bool:
    return any(word in line for word in words)


def _numbers(line: str) -> list[Decimal]:
    values = []
    for token in NUMBER_RE.findall(line):
        # Las cifras sueltas de más de 9 dígitos (RUC, teléfonos, códigos) no son montos.
        if len(re.sub(r"\D", "", token)) > 9:
            continue
        value = parse_amount(token)
        if value is not None and 0 < value <= MAX_AMOUNT:
            values.append(value)
    return values


def find_amount(lines: list[str]) -> Decimal | None:
    normalized = [normalize(line) for line in lines]
    labeled: list[Decimal] = []
    for line, plain in zip(lines, normalized, strict=True):
        if _has(plain, TOTAL_WORDS) and not _has(plain, NOT_TOTAL_WORDS):
            labeled += _numbers(line)
    if labeled:
        return max(labeled)
    # Sin una línea de total: el mayor monto que aparezca fuera de las líneas de identificación,
    # de fechas o de descuentos.
    candidates: list[Decimal] = []
    for line, plain in zip(lines, normalized, strict=True):
        if _has(plain, ID_WORDS) or _has(plain, NOT_TOTAL_WORDS) or DATE_RE.search(line):
            continue
        candidates += _numbers(line)
    return max(candidates) if candidates else None


def find_date(text: str, today: dt.date) -> dt.date | None:
    for match in DATE_RE.finditer(text):
        found = parse_date(match.group(1), today)
        # Un ticket no puede ser de mañana en adelante ni de hace más de 2 años.
        if found and today - dt.timedelta(days=730) <= found <= today:
            return found
    return None


def find_merchant(lines: list[str]) -> str:
    for line in lines[:8]:
        plain = normalize(line)
        letters = sum(c.isalpha() for c in line)
        if letters < 3 or _has(plain, ID_WORDS) or _has(plain, TOTAL_WORDS):
            continue
        if letters < len(re.sub(r"\s", "", line)) * 0.6:
            continue  # mayormente números o símbolos
        name = re.sub(r"[^\w\s&'.,-]", " ", line)
        name = re.sub(r"\s+", " ", name).strip(" .,-")
        return name.title()[:60] if name.isupper() else name[:60]
    return ""


def parse_receipt(text: str, today: dt.date) -> ReceiptGuess:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return ReceiptGuess(
        amount=find_amount(lines), date=find_date(text, today), merchant=find_merchant(lines)
    )
