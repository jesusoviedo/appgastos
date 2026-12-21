"""Alta de gastos e ingresos a partir de un mensaje de texto (por ejemplo, del bot de Telegram).

Ejemplos que entiende:

    25000 almuerzo                  gasto de hoy
    almuerzo 25.000 ayer #comida    con fecha y categoría elegida
    ingreso 3.000.000 sueldo        ingreso
    usd 10 netflix                  en moneda extra, con la última cotización usada
    usd 10 netflix @7500            ... o con una cotización indicada
    25k taxi                        "k" multiplica por mil
"""

import datetime as dt
import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from sqlmodel import Session, col, select

from app.models import Category, Expense, Income, IncomeCategory
from app.periods import Month

INCOME_WORDS = {"ingreso", "ingresos", "cobro", "cobre", "cobré", "+"}
EXPENSE_WORDS = {"gasto", "gastos", "-"}
MAIN_CURRENCY_WORDS = {"gs", "gs.", "₲", "pyg"}
DATE_WORDS = {"hoy": 0, "ayer": -1, "anteayer": -2, "antier": -2}
AMOUNT_PATTERN = re.compile(r"^(\d[\d.,]*)(k|mil)?$", re.IGNORECASE)
MAX_AMOUNT = Decimal("999999999999")


class EntryError(ValueError):
    """El mensaje no se pudo interpretar; el texto es apto para mostrárselo a quien lo escribió."""


@dataclass
class ParsedEntry:
    kind: str  # "expense" | "income"
    amount: Decimal
    date: dt.date
    description: str
    currency: str | None = None
    exchange_rate: Decimal | None = None
    category_hint: str | None = None
    warnings: list[str] = field(default_factory=list)


def normalize(text: str) -> str:
    """Minúsculas y sin tildes, para comparar."""
    plain = unicodedata.normalize("NFD", text)
    return "".join(c for c in plain if not unicodedata.combining(c)).lower().strip()


def parse_amount(token: str) -> Decimal | None:
    """Monto con separadores de miles y/o decimales ("25.000", "1,500.50", "10,5", "25k")."""
    match = AMOUNT_PATTERN.match(token)
    if not match:
        return None
    text, multiplier = match.group(1).rstrip(".,"), match.group(2)
    if not text:
        return None
    has_dot, has_comma = "." in text, "," in text
    if has_dot and has_comma:
        decimal_mark = "." if text.rfind(".") > text.rfind(",") else ","
    elif has_dot or has_comma:
        mark = "." if has_dot else ","
        parts = text.split(mark)
        # Un único separador seguido de 1-2 dígitos es decimal; con 3, miles (25.000).
        decimal_mark = mark if len(parts) == 2 and len(parts[1]) in (1, 2) else None
    else:
        decimal_mark = None
    if decimal_mark:
        whole, fraction = text.rsplit(decimal_mark, 1)
        if not fraction.isdigit():
            return None
        normalized = f"{re.sub(r'\D', '', whole)}.{fraction}"
    else:
        normalized = re.sub(r"\D", "", text)
    try:
        value = Decimal(normalized)
    except InvalidOperation:
        return None
    return value * 1000 if multiplier else value


def parse_date(token: str, today: dt.date) -> dt.date | None:
    """«hoy», «ayer», «anteayer», 2026-05-10, 10/05, 10/05/26, 10-05-2026 o 10.05.2026.

    Sin año, una fecha futura se entiende del año pasado ("28/12" escrito en enero)."""
    word = normalize(token)
    if word in DATE_WORDS:
        return today + dt.timedelta(days=DATE_WORDS[word])
    explicit_year = True
    if match := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", token):
        year, month, day = int(match[1]), int(match[2]), int(match[3])
    elif match := re.fullmatch(r"(\d{1,2})([/-])(\d{1,2})(?:\2(\d{2,4}))?", token):
        day, month, explicit_year = int(match[1]), int(match[3]), match[4] is not None
        year = int(match[4]) if match[4] else today.year
    elif match := re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{2,4})", token):
        day, month, year = int(match[1]), int(match[2]), int(match[3])
    else:
        return None
    year += 2000 if year < 100 else 0
    try:
        date = dt.date(year, month, day)
        if not explicit_year and date > today:
            date = dt.date(year - 1, month, day)
    except ValueError:
        return None
    return date


def parse_message(
    text: str, extra_currencies: list[str], today: dt.date, main_currency: str = "PYG"
) -> ParsedEntry:
    """Interpreta el texto o lanza `EntryError` explicando qué falta."""
    kind = "expense"
    amount: Decimal | None = None
    currency: str | None = None
    rate: Decimal | None = None
    date: dt.date | None = None
    hint: str | None = None
    words: list[str] = []
    extras = {c.upper() for c in extra_currencies}
    aliases = {"US$": "USD", "U$S": "USD", "U$": "USD", "$US": "USD"}
    last_was_amount = False

    for token in text.split():
        lowered = normalize(token)
        upper = token.upper().rstrip(".")
        currency_code = aliases.get(upper, upper)
        was_amount, last_was_amount = last_was_amount, False
        if lowered in INCOME_WORDS and not words and amount is None:
            kind = "income"
        elif lowered in EXPENSE_WORDS and not words and amount is None:
            kind = "expense"
        elif token.startswith("#") and len(token) > 1:
            hint = token[1:]
        elif token.startswith("@") and parse_amount(token[1:]) is not None:
            rate = parse_amount(token[1:])
        elif currency_code in extras and currency is None:
            currency = currency_code
        elif lowered in MAIN_CURRENCY_WORDS or upper == main_currency.upper():
            continue
        elif lowered == "mil" and was_amount and amount is not None:
            amount *= 1000
        elif date is None and (parsed := parse_date(token, today)) is not None:
            date = parsed
        elif amount is None and (value := parse_amount(token)) is not None:
            amount, last_was_amount = value, True
        else:
            words.append(token)

    if amount is None or amount <= 0:
        raise EntryError(
            "No encontré el monto. Escribí por ejemplo: 25000 almuerzo (o /ayuda para ver más)."
        )
    if amount > MAX_AMOUNT:
        raise EntryError("El monto es demasiado grande.")
    if rate is not None and currency is None:
        raise EntryError("Indicaste una cotización pero no la moneda (por ejemplo: usd 10 @7500).")
    description = " ".join(words).strip()[:255] or ("Ingreso" if kind == "income" else "Gasto")
    description = description[:1].upper() + description[1:]
    return ParsedEntry(
        kind=kind,
        amount=amount.quantize(Decimal("0.01")),
        date=date or today,
        description=description,
        currency=currency,
        exchange_rate=rate,
        category_hint=hint,
    )


def _match_category(hint: str, names: dict[int, str]) -> int | None:
    needle = normalize(hint)
    if not needle:
        return None
    for category_id, name in names.items():
        if normalize(name) == needle:
            return category_id
    for category_id, name in names.items():
        if normalize(name).startswith(needle):
            return category_id
    for category_id, name in names.items():
        if needle in normalize(name):
            return category_id
    return None


def resolve_expense_category(session: Session, entry: ParsedEntry) -> int:
    """Categoría por orden de prioridad: #etiqueta, la del último gasto con esa descripción,
    una cuyo nombre aparezca en la descripción, «Otros» o la primera que haya."""
    categories = {c.id: c.name for c in session.exec(select(Category).order_by(col(Category.id)))}
    if not categories:
        raise EntryError("Todavía no hay categorías de gastos: creá una desde la app.")
    if entry.category_hint:
        found = _match_category(entry.category_hint, categories)
        if found is None:
            options = ", ".join(sorted(categories.values()))
            raise EntryError(
                f"No existe la categoría «{entry.category_hint}». Opciones: {options}."
            )
        return found
    last = session.exec(
        select(Expense.category_id)
        .where(Expense.description.ilike(entry.description))  # type: ignore[attr-defined]
        .order_by(col(Expense.date).desc(), col(Expense.id).desc())
        .limit(1)
    ).first()
    if last in categories:
        return last
    words = set(normalize(entry.description).split())
    for category_id, name in categories.items():
        if normalize(name) in words:
            return category_id
    for category_id, name in categories.items():
        if normalize(name) == "otros":
            return category_id
    return next(iter(categories))


def resolve_income_category(session: Session, entry: ParsedEntry) -> int | None:
    categories = {
        c.id: c.name for c in session.exec(select(IncomeCategory).order_by(col(IncomeCategory.id)))
    }
    if entry.category_hint:
        found = _match_category(entry.category_hint, categories)
        if found is None:
            options = ", ".join(sorted(categories.values())) or "ninguna"
            raise EntryError(
                f"No existe la categoría de ingresos «{entry.category_hint}». Opciones: {options}."
            )
        return found
    return session.exec(
        select(Income.category_id)
        .where(Income.description.ilike(entry.description))  # type: ignore[attr-defined]
        .where(col(Income.category_id).is_not(None))
        .order_by(col(Income.date).desc(), col(Income.id).desc())
        .limit(1)
    ).first()


def month_of(entry: ParsedEntry) -> Month:
    return Month.of(entry.date)
