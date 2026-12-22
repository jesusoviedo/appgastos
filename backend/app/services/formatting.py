"""Formato de montos según la configuración regional."""

from decimal import Decimal

from app.config import Settings

_SEPARATORS = {"es": (".", ","), "pt": (".", ","), "de": (".", ","), "it": (".", ",")}


def format_number(value: Decimal | float, decimals: int, locale: str) -> str:
    group, mark = _SEPARATORS.get(locale.split("-")[0].lower(), (",", "."))
    text = f"{abs(float(value)):,.{decimals}f}"
    text = text.replace(",", "\0").replace(".", mark).replace("\0", group)
    return f"-{text}" if float(value) < 0 else text


def money(value: Decimal | float, settings: Settings, currency: str | None = None) -> str:
    code = currency or settings.currency_code
    decimals = settings.currency_decimals if currency is None else 2
    return f"{format_number(value, decimals, settings.locale)} {code}"
