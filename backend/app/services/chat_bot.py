"""Lógica de conversación del bot: de un mensaje de texto a un movimiento y su respuesta.

No depende de Telegram: recibe el texto y devuelve lo que hay que contestar, así se prueba sin red.
"""

from fastapi import HTTPException
from sqlmodel import Session, select

from app.config import Settings
from app.models import Category, Expense, Income
from app.periods import Month
from app.services import ocr, reports
from app.services.budgets import budget_status
from app.services.chat_entry import (
    EntryError,
    ParsedEntry,
    normalize,
    parse_message,
    resolve_expense_category,
    resolve_income_category,
)
from app.services.formatting import format_number, money
from app.services.money import last_exchange_rate, normalize_currency
from app.services.receipts import scan_receipt

HELP = """Hola, soy Pirapire: tu plata, clara y a tiempo.

Cargá gastos escribiendo el monto y qué fue:

• 25000 almuerzo
• almuerzo 25.000 ayer
• 45k super #supermercado (con # elegís la categoría)
• ingreso 3.000.000 sueldo
• usd 10 netflix (usa la última cotización) o usd 10 netflix @7500
• Fechas: hoy, ayer, anteayer, 10/06 o 10/06/2026
• Mandá la foto de un ticket: leo el total, la fecha y el comercio, y te pido confirmar

Comandos:
/resumen — cómo va el mes
/deshacer — borra lo último que cargaste por acá
/categorias — categorías disponibles
/avisos — qué avisos te mando (alertas, resumen semanal, recordatorio)
/ayuda — este mensaje"""

UNDO_LIMIT = 20
CONFIRM_WORDS = {"si", "s", "ok", "dale", "listo", "confirmo", "confirmar", "guardar", "yes"}
CANCEL_WORDS = {"no", "n", "cancelar", "descartar", "cancela"}
# Ticket leído que espera confirmación en cada chat. Solo vive en memoria: si el backend se
# reinicia, hay que volver a mandar la foto.
_pending: dict[int, ParsedEntry] = {}
# Qué se cargó en cada chat, para /deshacer: [("expense" | "income", id), ...].
_history: dict[int, list[tuple[str, int]]] = {}


def _budget_warning(before: dict, after: dict, category_id: int, settings: Settings) -> str | None:
    rank = {"ok": 0, "warning": 1, "over": 2}
    now = next((i for i in after["items"] if i["category_id"] == category_id), None)
    if now is None or now["level"] == "ok":
        return None
    previous = next((i for i in before["items"] if i["category_id"] == category_id), None)
    if previous and rank[previous["level"]] >= rank[now["level"]]:
        return None
    detail = f"{money(now['spent'], settings)} de {money(now['limit'], settings)}"
    if now["level"] == "over":
        return f"🚨 Superaste el presupuesto de {now['name']}: {detail}."
    return f"⚠️ Ya usaste el {round(now['pct'])} % del presupuesto de {now['name']} ({detail})."


def record_entry(session: Session, settings: Settings, chat_id: int, entry: ParsedEntry) -> str:
    """Guarda el movimiento y arma la respuesta."""
    rate = entry.exchange_rate
    if entry.currency and rate is None:
        rate = last_exchange_rate(session, entry.currency)
        if rate is None:
            raise EntryError(
                f"Todavía no tengo una cotización de {entry.currency}. "
                f"Indicala en el mensaje, por ejemplo: {entry.currency.lower()} 10 @7500."
            )
    try:
        currency, rate = normalize_currency(entry.currency, rate)
    except HTTPException as exc:
        raise EntryError(str(exc.detail)) from exc

    warning = None
    if entry.kind == "expense":
        category_id = resolve_expense_category(session, entry)
        before = budget_status(session, Month.of(entry.date))
        record: Expense | Income = Expense(
            amount=entry.amount,
            date=entry.date,
            description=entry.description,
            category_id=category_id,
            is_recurring=False,
            currency=currency,
            exchange_rate=rate,
        )
        session.add(record)
        session.commit()
        session.refresh(record)
        after = budget_status(session, Month.of(entry.date))
        warning = _budget_warning(before, after, category_id, settings)
        category = _category_names(session).get(category_id, "")
    else:
        category_id = resolve_income_category(session, entry)
        record = Income(
            amount=entry.amount,
            date=entry.date,
            description=entry.description,
            is_recurring=False,
            category_id=category_id,
            currency=currency,
            exchange_rate=rate,
        )
        session.add(record)
        session.commit()
        session.refresh(record)
        category = ""

    stack = _history.setdefault(chat_id, [])
    stack.append((entry.kind, record.id))  # type: ignore[arg-type]
    del stack[:-UNDO_LIMIT]

    lines = [
        "✅ " + ("Gasto" if entry.kind == "expense" else "Ingreso") + " registrado",
        f"{entry.description} · {money(entry.amount, settings, currency)}",
    ]
    if currency and rate:
        shown_rate = format_number(rate, 2, settings.locale)
        lines.append(f"≈ {money(entry.amount * rate, settings)} (a {shown_rate})")
    detail = " · ".join(p for p in (category, entry.date.strftime("%d/%m/%Y")) if p)
    lines.append(detail)
    if warning:
        lines.append(warning)
    lines.append("Si fue un error, mandá /deshacer.")
    return "\n".join(lines)


def _category_names(session: Session) -> dict[int, str]:
    return {c.id: c.name for c in session.exec(select(Category)) if c.id is not None}


def undo_last(session: Session, chat_id: int) -> str:
    stack = _history.get(chat_id) or []
    if not stack:
        return "No hay nada para deshacer (solo puedo borrar lo que cargaste por acá)."
    kind, record_id = stack.pop()
    model = Expense if kind == "expense" else Income
    record = session.get(model, record_id)
    if record is None:
        return "Eso ya no existe (¿lo borraste desde la app?)."
    description = record.description
    session.delete(record)
    session.commit()
    return f"↩️ Borré «{description}»."


def summary(session: Session, settings: Settings) -> str:
    month = Month.of(settings.today())
    report = reports.monthly_report(session, month)
    totals = report["totals"]
    lines = [
        f"📊 {month}",
        f"Ingresos: {money(totals['income'], settings)}",
        f"Gastos: {money(totals['expense'], settings)}",
        f"Balance: {money(totals['balance'], settings)}",
    ]
    top = [c for c in report["by_category"] if c["current"] > 0][:3]
    if top:
        lines.append("")
        lines.append("Lo que más pesa:")
        lines += [f"• {c['name']}: {money(c['current'], settings)}" for c in top]
    flagged = [i for i in budget_status(session, month)["items"] if i["level"] != "ok"]
    if flagged:
        lines.append("")
        lines.append("Presupuestos:")
        for item in flagged:
            icon = "🚨" if item["level"] == "over" else "⚠️"
            lines.append(f"{icon} {item['name']}: {round(item['pct'])} %")
    return "\n".join(lines)


def handle_text(session: Session, settings: Settings, chat_id: int, text: str) -> str:
    """Respuesta del bot a un mensaje de un chat autorizado."""
    text = text.strip()
    if text.startswith("/"):
        command = text.split()[0].split("@")[0].lower()
        if command in ("/start", "/ayuda", "/help"):
            return HELP
        if command == "/resumen":
            return summary(session, settings)
        if command == "/deshacer":
            return undo_last(session, chat_id)
        if command == "/avisos":
            # Import local: notifications usa el resumen de este módulo.
            from app.services import notifications

            argument = text.split(maxsplit=1)[1] if " " in text else ""
            return notifications.handle_command(session, settings, chat_id, argument)
        if command == "/categorias":
            names = sorted(_category_names(session).values())
            return "Categorías de gastos:\n" + "\n".join(f"• {n}" for n in names)
        return "No conozco ese comando. Mandá /ayuda para ver lo que puedo hacer."
    pending = _pending.pop(chat_id, None)
    if pending is not None:
        answer = normalize(text).strip("¡!.¿?, ")
        if answer in CONFIRM_WORDS:
            try:
                return record_entry(session, settings, chat_id, pending)
            except EntryError as exc:
                return f"❌ {exc}"
        if answer in CANCEL_WORDS:
            return "Listo, descarté el ticket."
        # Cualquier otro mensaje es un gasto nuevo (por ejemplo, el ticket corregido a mano).
    try:
        entry = parse_message(
            text, settings.extra_currency_list, settings.today(), settings.currency_code
        )
        return record_entry(session, settings, chat_id, entry)
    except EntryError as exc:
        return f"❌ {exc}"


def handle_photo(session: Session, settings: Settings, chat_id: int, image: bytes) -> str:
    """Lee un ticket y propone el gasto; se guarda cuando el chat contesta «sí»."""
    _pending.pop(chat_id, None)
    try:
        scan = scan_receipt(session, settings, image)
    except ocr.OcrError as exc:
        return f"❌ {exc}"
    if scan.amount is None:
        return (
            "🧾 No pude encontrar el total en el ticket. "
            "Cargalo escribiendo el monto, por ejemplo: 55000 super."
        )
    category = _category_names(session).get(scan.category_id) if scan.category_id else None
    entry = ParsedEntry(
        kind="expense",
        amount=scan.amount,
        date=scan.date,
        description=scan.description or "Ticket",
        category_hint=category,
    )
    _pending[chat_id] = entry
    lines = [
        "🧾 Leí este ticket:",
        f"• Monto: {money(scan.amount, settings)}",
        f"• Fecha: {scan.date:%d/%m/%Y}"
        + ("" if scan.found.date else " (no la encontré: puse hoy)"),
        f"• Comercio: {entry.description}" + ("" if scan.found.merchant else " (no lo encontré)"),
        f"• Categoría: {category or 'la elijo según el comercio'}",
        "",
        "Respondé «sí» para guardarlo o «no» para descartarlo. "
        "Si algo está mal, mandalo escrito, por ejemplo: 55000 super.",
    ]
    return "\n".join(lines)


def unauthorized_reply(chat_id: int) -> str:
    return (
        "Este chat no está autorizado para cargar gastos.\n"
        f"Tu ID de chat es {chat_id}: agregalo a TELEGRAM_ALLOWED_CHAT_IDS en el archivo .env "
        "y reiniciá el backend."
    )
