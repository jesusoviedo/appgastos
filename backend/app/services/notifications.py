"""Avisos que el bot manda sin que le pregunten: alertas nuevas, resumen semanal y recordatorio.

Todo es puro (sin red): `due_messages` decide qué mandar a cada chat y `mark_sent` anota lo enviado
en `job_run` para no repetirlo. El envío lo hace `app/notifier.py`.
"""

import datetime as dt
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func
from sqlmodel import Session, select

from app.config import Settings
from app.models import Expense, Income, JobRun, NotificationPref, utcnow
from app.periods import Month
from app.services.alerts import build_alerts
from app.services.chat_bot import summary
from app.services.chat_entry import normalize
from app.services.data import load_categories, load_expenses
from app.services.formatting import format_number, money

KINDS = {
    "alertas": ("alerts", "Alertas (presupuestos, gastos inusuales, vencimientos)"),
    "semanal": ("weekly", "Resumen semanal (los lunes)"),
    "recordatorio": ("reminder", "Recordatorio si pasan {days} días sin cargar nada"),
}


@dataclass
class Outgoing:
    chat_id: int
    text: str
    keys: list[str] = field(default_factory=list)


# --- Preferencias --------------------------------------------------------------------------------
def get_prefs(session: Session, chat_id: int) -> NotificationPref:
    """Preferencias del chat; sin fila guardada, todos los avisos activos."""
    return session.get(NotificationPref, chat_id) or NotificationPref(chat_id=chat_id)


def _save(session: Session, prefs: NotificationPref) -> None:
    prefs.updated_at = utcnow()
    session.add(prefs)
    session.commit()


def prefs_text(prefs: NotificationPref, settings: Settings) -> str:
    lines = ["🔔 Avisos de este chat:"]
    for _, (attr, label) in KINDS.items():
        state = "✅" if getattr(prefs, attr) else "❌"
        lines.append(f"{state} {label.format(days=settings.telegram_reminder_days)}")
    lines += [
        "",
        f"Se envían entre las {settings.telegram_notify_hour} y las "
        f"{settings.telegram_quiet_hour} h.",
        "Cambialos con /avisos on, /avisos off, /avisos alertas, /avisos semanal "
        "o /avisos recordatorio.",
    ]
    return "\n".join(lines)


def handle_command(session: Session, settings: Settings, chat_id: int, argument: str) -> str:
    """`/avisos [on|off|alertas|semanal|recordatorio]`."""
    prefs = get_prefs(session, chat_id)
    word = normalize(argument)
    if word in ("on", "si", "activar", "todos"):
        prefs.alerts = prefs.weekly = prefs.reminder = True
        _save(session, prefs)
    elif word in ("off", "no", "desactivar", "ninguno"):
        prefs.alerts = prefs.weekly = prefs.reminder = False
        _save(session, prefs)
    elif word in KINDS:
        attr = KINDS[word][0]
        setattr(prefs, attr, not getattr(prefs, attr))
        _save(session, prefs)
    elif word:
        return "No conozco esa opción.\n\n" + prefs_text(prefs, settings)
    return prefs_text(prefs, settings)


# --- Textos --------------------------------------------------------------------------------------
def _date(value: str) -> str:
    return dt.date.fromisoformat(value).strftime("%d/%m/%Y")


def alert_text(item: dict[str, Any], settings: Settings) -> str:
    """Una alerta en una línea: lo mismo que muestra el panel (`frontend/src/alerts.ts`)."""
    data = item["data"]
    icon = "🚨" if item["severity"] == "danger" else "⚠️"

    def m(key: str) -> str:
        return money(float(data[key]), settings)

    match item["kind"]:
        case "budget":
            if item["severity"] == "danger":
                detail = f"superaste el límite: {m('spent')} de {m('limit')}"
            else:
                detail = f"ya usaste el {round(data['pct'])} % ({m('spent')} de {m('limit')})"
            return f"{icon} Presupuesto de {item['category']}: {detail}."
        case "unusual_category":
            return (
                f"{icon} Gasto inusual en {item['category']}: llevás {m('spent')} este mes, "
                f"{round(data['pct_over'])} % más que lo habitual (unos {m('typical')} por mes)."
            )
        case "unusual_expense":
            times = data["amount"] / data["typical"] if data.get("typical") else 0
            extra = f", unas {format_number(times, 1, settings.locale)} veces lo habitual"
            return (
                f"{icon} Gasto fuera de lo común en {item['category']}: «{data['description']}» "
                f"({_date(data['date'])}) por {m('amount')}{extra if times >= 1 else ''}."
            )
        case "projection":
            title = (
                "A este ritmo cerrarías el mes en negativo"
                if item["severity"] == "danger"
                else "Casi todo el ingreso se iría en gastos"
            )
            return (
                f"{icon} {title}: gastos estimados {m('expected_expense')} frente a ingresos "
                f"de {m('expected_income')} (balance {m('expected_balance')})."
            )
        case "debt":
            days = int(data["days"])
            if days < 0:
                when = f"venció hace {-days} día{'' if days == -1 else 's'}"
            elif days == 0:
                when = "vence hoy"
            else:
                when = f"vence en {days} día{'' if days == 1 else 's'}"
            who = (
                f"Tenés que pagarle a {data['person']}"
                if data["direction"] == "owe"
                else f"{data['person']} te debe"
            )
            return f"{icon} {who}: quedan {m('pending')} y {when} ({_date(data['due_date'])})."
        case "goal":
            return (
                f"{icon} La meta «{data['name']}» se pasó de fecha ({_date(data['target_date'])}): "
                f"llevás el {round(data['percent'])} % y faltan {m('remaining')}."
            )
    return f"{icon} {item['kind']}"


def weekly_summary(session: Session, settings: Settings, today: dt.date) -> str:
    """Lo gastado la semana anterior (lunes a domingo) contra la previa, y cómo va el mes."""
    start = today - dt.timedelta(days=today.weekday() + 7)
    end = start + dt.timedelta(days=7)
    week = load_expenses(session, start, end)
    previous = load_expenses(session, start - dt.timedelta(days=7), start)
    spent, before = float(week["amount"].sum()), float(previous["amount"].sum())
    last_day = end - dt.timedelta(days=1)
    lines = [
        f"🗓️ Tu semana del {start:%d/%m} al {last_day:%d/%m}",
        f"Gastaste {money(spent, settings)}",
    ]
    if before:
        change = (spent - before) / before * 100
        arrow = "más" if change > 0 else "menos"
        lines[-1] += (
            f", un {format_number(abs(change), 0, settings.locale)} % {arrow} que la semana previa."
        )
    else:
        lines[-1] += "."
    by_category = week.groupby("category_id")["amount"].sum().sort_values(ascending=False)
    names = {k: c.name for k, c in load_categories(session).items()}
    top = [(names.get(k, "?"), v) for k, v in by_category.items() if v > 0][:3]
    if top:
        lines += ["", "Lo que más pesó:"] + [f"• {n}: {money(v, settings)}" for n, v in top]
    return "\n".join(lines) + "\n\n" + summary(session, settings)


def reminder_text(days: int) -> str:
    return (
        f"📝 Hace {days} días que no cargás nada. ¿Te olvidaste de algún gasto?\n"
        "Mandámelo como «25000 almuerzo» o con la foto del ticket."
    )


# --- Qué mandar ----------------------------------------------------------------------------------
def _sent(session: Session, keys: list[str]) -> set[str]:
    if not keys:
        return set()
    return set(session.exec(select(JobRun.key).where(JobRun.key.in_(keys))).all())  # type: ignore[attr-defined]


def _as_utc(value: dt.datetime) -> dt.datetime:
    return value if value.tzinfo else value.replace(tzinfo=dt.UTC)


def last_activity(session: Session) -> dt.datetime | None:
    """Cuándo se cargó el último gasto o ingreso (no la fecha del movimiento)."""
    values = [
        session.exec(select(func.max(Expense.created_at))).one(),
        session.exec(select(func.max(Income.created_at))).one(),
    ]
    present = [_as_utc(v) for v in values if v is not None]
    return max(present) if present else None


def due_messages(session: Session, settings: Settings, now: dt.datetime) -> list[Outgoing]:
    """Lo que hay que mandar ahora a cada chat autorizado. `now` va en la zona de TIMEZONE."""
    if not settings.telegram_chat_ids:
        return []
    if not settings.telegram_notify_hour <= now.hour < settings.telegram_quiet_hour:
        return []  # de noche no se escribe
    today = now.date()
    outgoing: list[Outgoing] = []
    alerts: list[dict[str, Any]] | None = None
    activity = last_activity(session)

    for chat_id in sorted(settings.telegram_chat_ids):
        prefs = get_prefs(session, chat_id)

        if prefs.alerts:
            if alerts is None:
                alerts = build_alerts(session, Month.of(today), today)
            keyed = [(f"{chat_id}:alert:{a['id']}", a) for a in alerts]
            done = _sent(session, [k for k, _ in keyed])
            new = [(k, a) for k, a in keyed if k not in done]
            if new:
                header = "🔔 Nueva alerta:" if len(new) == 1 else f"🔔 {len(new)} alertas nuevas:"
                body = "\n".join(alert_text(a, settings) for _, a in new)
                outgoing.append(Outgoing(chat_id, f"{header}\n{body}", [k for k, _ in new]))

        if prefs.weekly and today.weekday() == 0:
            year, week, _ = today.isocalendar()
            key = f"{chat_id}:weekly:{year}-W{week:02d}"
            if not _sent(session, [key]):
                outgoing.append(Outgoing(chat_id, weekly_summary(session, settings, today), [key]))

        if prefs.reminder and activity is not None:
            idle = now.astimezone(dt.UTC) - activity
            if idle >= dt.timedelta(days=settings.telegram_reminder_days):
                key = f"{chat_id}:reminder:{activity:%Y%m%d%H%M%S}"
                if not _sent(session, [key]):
                    outgoing.append(Outgoing(chat_id, reminder_text(idle.days), [key]))
    return outgoing


def mark_sent(session: Session, keys: list[str]) -> None:
    for key in keys:
        if session.get(JobRun, key) is None:
            session.add(JobRun(key=key))
    session.commit()
