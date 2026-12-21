"""Moneda principal y monedas extra: validación y conversión."""

from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func

from app.config import get_settings


def base_amount(model: Any) -> Any:
    """Expresión SQL: monto del movimiento convertido a la moneda principal."""
    return model.amount * func.coalesce(model.exchange_rate, 1)


def to_base(amount: Decimal, rate: Decimal | None) -> Decimal:
    return amount if rate is None else amount * rate


def normalize_currency(
    currency: str | None, rate: Decimal | None
) -> tuple[str | None, Decimal | None]:
    """Valida la moneda y la cotización; la moneda principal se guarda vacía y sin cotización."""
    settings = get_settings()
    code = (currency or "").strip().upper()
    if not code or code == settings.currency_code.upper():
        return None, None
    if code not in settings.extra_currency_list:
        allowed = ", ".join([settings.currency_code, *settings.extra_currency_list])
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"Moneda no disponible. Opciones: {allowed}"
        )
    if rate is None or rate <= 0:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"Indicá la cotización de {code}"
        )
    return code, rate


def apply_currency_changes(changes: dict[str, Any], current: Any) -> None:
    """Si un PATCH toca la moneda o la cotización, las valida juntas con lo que ya había."""
    if "currency" not in changes and "exchange_rate" not in changes:
        return
    currency, rate = normalize_currency(
        changes.get("currency", current.currency),
        changes.get("exchange_rate", current.exchange_rate),
    )
    changes["currency"] = currency
    changes["exchange_rate"] = rate
