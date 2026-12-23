"""Avisos del bot: alertas nuevas, resumen semanal, recordatorio y /avisos (sin red)."""

import asyncio
import datetime as dt
import json
from contextlib import nullcontext
from decimal import Decimal
from zoneinfo import ZoneInfo

import httpx
import pytest
from sqlmodel import Session, select

from app import notifier
from app.config import Settings
from app.models import Budget, Category, Expense, Income, JobRun
from app.services import chat_bot, notifications

TZ = ZoneInfo("America/Asuncion")
MONDAY = dt.datetime(2026, 12, 21, 10, 0, tzinfo=TZ)  # lunes
TUESDAY = MONDAY + dt.timedelta(days=1)
CHAT, OTHER = 4242, 777


@pytest.fixture
def settings() -> Settings:
    return Settings(
        telegram_bot_token="123:abc",
        telegram_allowed_chat_ids=f"{CHAT}",
        timezone="America/Asuncion",
        database_url="sqlite://",
    )


@pytest.fixture
def category(session: Session) -> Category:
    category = Category(name="Super", color="#5470c6")
    session.add(category)
    session.commit()
    session.refresh(category)
    return category


def _expense(session: Session, category: Category, amount: int, date: dt.date, created=None):
    expense = Expense(
        amount=Decimal(amount), date=date, description="Compra", category_id=category.id
    )
    if created is not None:
        expense.created_at = created
    session.add(expense)
    session.commit()
    return expense


def _over_budget(session: Session, category: Category) -> None:
    session.add(Budget(category_id=category.id, amount=Decimal(100_000)))
    _expense(session, category, 150_000, dt.date(2026, 12, 5))


def _kind(messages, kind: str):
    return [m for m in messages if any(f":{kind}:" in k for k in m.keys)]


# --- Alertas --------------------------------------------------------------------------------------
def test_each_alert_is_sent_once(session: Session, settings: Settings, category: Category) -> None:
    _over_budget(session, category)
    first = _kind(notifications.due_messages(session, settings, MONDAY), "alert")
    assert len(first) == 1 and first[0].chat_id == CHAT
    assert "Presupuesto de Super" in first[0].text and "superaste el límite" in first[0].text
    notifications.mark_sent(session, first[0].keys)
    assert _kind(notifications.due_messages(session, settings, MONDAY), "alert") == []


def test_only_the_new_alerts_are_sent(
    session: Session, settings: Settings, category: Category
) -> None:
    _over_budget(session, category)
    notifications.mark_sent(
        session, _kind(notifications.due_messages(session, settings, MONDAY), "alert")[0].keys
    )
    other = Category(name="Indumentaria", color="#123456")
    session.add(other)
    session.commit()
    session.add(Budget(category_id=other.id, amount=Decimal(10_000)))
    _expense(session, other, 9_000, dt.date(2026, 12, 6))  # 90 %: aviso
    new = _kind(notifications.due_messages(session, settings, MONDAY), "alert")
    assert len(new) == 1 and "Indumentaria" in new[0].text and "Super" not in new[0].text
    assert "ya usaste el 90 %" in new[0].text


def test_each_chat_tracks_what_it_received(session: Session, category: Category) -> None:
    two = Settings(telegram_allowed_chat_ids=f"{CHAT},{OTHER}", timezone="America/Asuncion")
    _over_budget(session, category)
    messages = _kind(notifications.due_messages(session, two, MONDAY), "alert")
    assert {m.chat_id for m in messages} == {CHAT, OTHER}
    notifications.mark_sent(session, next(m for m in messages if m.chat_id == CHAT).keys)
    pending = _kind(notifications.due_messages(session, two, MONDAY), "alert")
    assert [m.chat_id for m in pending] == [OTHER]


@pytest.mark.parametrize("hour", [7, 8, 22, 23])
def test_nothing_is_sent_at_night(
    session: Session, settings: Settings, category: Category, hour: int
) -> None:
    _over_budget(session, category)
    assert notifications.due_messages(session, settings, MONDAY.replace(hour=hour)) == []


def test_without_allowed_chats_nothing_is_sent(session: Session, category: Category) -> None:
    _over_budget(session, category)
    assert notifications.due_messages(session, Settings(telegram_allowed_chat_ids=""), MONDAY) == []


# --- Resumen semanal ------------------------------------------------------------------------------
def test_weekly_summary_on_mondays_only(
    session: Session, settings: Settings, category: Category
) -> None:
    _expense(session, category, 60_000, dt.date(2026, 12, 15))  # semana anterior (lun 14 a dom 20)
    _expense(session, category, 40_000, dt.date(2026, 12, 20))
    _expense(session, category, 50_000, dt.date(2026, 12, 9))  # la previa
    weekly = _kind(notifications.due_messages(session, settings, MONDAY), "weekly")
    assert len(weekly) == 1
    text = weekly[0].text
    assert "del 14/12 al 20/12" in text
    assert "Gastaste 100.000 PYG, un 100 % más que la semana previa" in text
    assert "• Super: 100.000 PYG" in text and "📊 2026-12" in text
    assert weekly[0].keys == [f"{CHAT}:weekly:2026-W52"]
    notifications.mark_sent(session, weekly[0].keys)
    assert _kind(notifications.due_messages(session, settings, MONDAY), "weekly") == []
    assert _kind(notifications.due_messages(session, settings, TUESDAY), "weekly") == []


def test_weekly_waits_for_the_configured_hour(session: Session, settings: Settings) -> None:
    late = settings.model_copy(update={"telegram_notify_hour": 11})
    assert _kind(notifications.due_messages(session, late, MONDAY), "weekly") == []
    assert (
        len(_kind(notifications.due_messages(session, late, MONDAY.replace(hour=11)), "weekly"))
        == 1
    )


# --- Recordatorio ---------------------------------------------------------------------------------
def test_reminder_once_per_idle_streak(
    session: Session, settings: Settings, category: Category
) -> None:
    loaded = MONDAY.astimezone(dt.UTC) - dt.timedelta(days=2)
    _expense(session, category, 1000, dt.date(2026, 12, 19), created=loaded)
    assert _kind(notifications.due_messages(session, settings, MONDAY), "reminder") == []
    three_days = MONDAY + dt.timedelta(days=1)
    reminder = _kind(notifications.due_messages(session, settings, three_days), "reminder")
    assert len(reminder) == 1 and "Hace 3 días" in reminder[0].text
    notifications.mark_sent(session, reminder[0].keys)
    assert (
        _kind(
            notifications.due_messages(session, settings, three_days + dt.timedelta(days=2)),
            "reminder",
        )
        == []
    )
    # Carga algo nuevo y vuelve a pasar el tiempo: otro recordatorio.
    session.add(
        Income(
            amount=Decimal(5),
            date=dt.date(2026, 12, 23),
            description="x",
            created_at=three_days.astimezone(dt.UTC),
        )
    )
    session.commit()
    again = _kind(
        notifications.due_messages(session, settings, three_days + dt.timedelta(days=4)), "reminder"
    )
    assert len(again) == 1 and again[0].keys != reminder[0].keys


def test_no_reminder_without_data(session: Session, settings: Settings) -> None:
    assert _kind(notifications.due_messages(session, settings, MONDAY), "reminder") == []


# --- /avisos --------------------------------------------------------------------------------------
def test_avisos_command(session: Session, settings: Settings, category: Category) -> None:
    status = chat_bot.handle_text(session, settings, CHAT, "/avisos")
    assert status.count("✅") == 3 and "entre las 9 y las 22 h" in status
    off = chat_bot.handle_text(session, settings, CHAT, "/avisos off")
    assert off.count("❌") == 3
    _over_budget(session, category)
    assert notifications.due_messages(session, settings, MONDAY) == []
    weekly_only = chat_bot.handle_text(session, settings, CHAT, "/avisos semanal")
    assert weekly_only.count("✅") == 1
    messages = notifications.due_messages(session, settings, MONDAY)
    assert [k for m in messages for k in m.keys] == [f"{CHAT}:weekly:2026-W52"]
    assert chat_bot.handle_text(session, settings, CHAT, "/avisos on").count("✅") == 3
    assert "No conozco esa opción" in chat_bot.handle_text(
        session, settings, CHAT, "/avisos cualquiera"
    )
    assert "/avisos" in chat_bot.HELP


# --- Textos de cada alerta ------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("item", "expected"),
    [
        (
            {
                "kind": "debt",
                "severity": "danger",
                "category": "",
                "data": {
                    "person": "Ana",
                    "direction": "owe",
                    "pending": 250000,
                    "due_date": "2026-12-01",
                    "days": -20,
                },
            },
            "🚨 Tenés que pagarle a Ana: quedan 250.000 PYG y venció hace 20 días (01/12/2026).",
        ),
        (
            {
                "kind": "debt",
                "severity": "warning",
                "category": "",
                "data": {
                    "person": "Luis",
                    "direction": "owed",
                    "pending": 1000,
                    "due_date": "2026-12-22",
                    "days": 1,
                },
            },
            "⚠️ Luis te debe: quedan 1.000 PYG y vence en 1 día (22/12/2026).",
        ),
        (
            {
                "kind": "goal",
                "severity": "warning",
                "category": "",
                "data": {
                    "name": "Viaje",
                    "target_date": "2026-11-30",
                    "remaining": 500000,
                    "percent": 50.4,
                },
            },
            "⚠️ La meta «Viaje» se pasó de fecha (30/11/2026): llevás el 50 % y faltan 500.000 PYG.",
        ),
        (
            {
                "kind": "unusual_expense",
                "severity": "warning",
                "category": "Salud",
                "data": {
                    "description": "Dentista",
                    "date": "2026-12-10",
                    "amount": 900000,
                    "typical": 200000,
                },
            },
            "⚠️ Gasto fuera de lo común en Salud: «Dentista» (10/12/2026) por 900.000 PYG, "
            "unas 4,5 veces lo habitual.",
        ),
        (
            {
                "kind": "projection",
                "severity": "danger",
                "category": "",
                "data": {"expected_expense": 120, "expected_income": 100, "expected_balance": -20},
            },
            "🚨 A este ritmo cerrarías el mes en negativo: gastos estimados 120 PYG frente a "
            "ingresos de 100 PYG (balance -20 PYG).",
        ),
        (
            {
                "kind": "unusual_category",
                "severity": "warning",
                "category": "Ocio",
                "data": {"spent": 300000, "typical": 100000, "pct_over": 200},
            },
            "⚠️ Gasto inusual en Ocio: llevás 300.000 PYG este mes, 200 % más que lo habitual "
            "(unos 100.000 PYG por mes).",
        ),
    ],
)
def test_alert_texts(item: dict, expected: str, settings: Settings) -> None:
    assert notifications.alert_text(item, settings) == expected


# --- Envío ----------------------------------------------------------------------------------------
class FakeTelegram:
    def __init__(self, status: int = 200) -> None:
        self.status = status
        self.sent: list[dict] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(json.loads(request.content))
        return httpx.Response(self.status, json={"ok": self.status == 200})


def _send(session: Session, settings: Settings, fake: FakeTelegram, monkeypatch) -> int:
    monkeypatch.setattr(Settings, "now", lambda self: MONDAY)

    async def go() -> int:
        async with httpx.AsyncClient(
            base_url="https://telegram.test/bot", transport=httpx.MockTransport(fake.handler)
        ) as client:
            return await notifier.send_due(client, settings, lambda: nullcontext(session))

    return asyncio.run(go())


def test_send_marks_only_after_telegram_accepts(
    session: Session, settings: Settings, category: Category, monkeypatch: pytest.MonkeyPatch
) -> None:
    _over_budget(session, category)
    failing = FakeTelegram(status=500)
    assert _send(session, settings, failing, monkeypatch) == 0
    assert failing.sent and session.exec(select(JobRun)).first() is None  # se reintenta después
    ok = FakeTelegram()
    sent = _send(session, settings, ok, monkeypatch)
    assert sent == len(ok.sent) >= 2  # alertas y resumen semanal
    assert {m["chat_id"] for m in ok.sent} == {CHAT}
    again = FakeTelegram()
    assert _send(session, settings, again, monkeypatch) == 0 and again.sent == []
