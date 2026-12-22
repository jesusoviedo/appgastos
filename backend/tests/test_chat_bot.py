"""Alta por mensaje de texto y bot de Telegram (sin red)."""

import asyncio
import datetime as dt
from contextlib import nullcontext
from decimal import Decimal

import httpx
import pytest
from sqlmodel import Session, select

from app import telegram_bot
from app.config import Settings
from app.models import Budget, Category, Expense, Income
from app.services import chat_bot
from app.services.chat_entry import EntryError, parse_message

TODAY = dt.date(2026, 6, 15)
CHAT = 4242


def parse(text: str, extras: list[str] | None = None):
    return parse_message(text, extras if extras is not None else ["USD"], TODAY)


# --- Parser ------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("25000 almuerzo", "25000"),
        ("almuerzo 25.000", "25000"),
        ("Gs. 45.000 super", "45000"),
        ("1.234.567 reparación", "1234567"),
        ("25k taxi", "25000"),
        ("25 mil taxi", "25000"),
        ("taxi 1.500,50", "1500.50"),
        ("taxi 1,500.50", "1500.50"),
        ("taxi 10,5", "10.50"),
    ],
)
def test_parse_amounts(text: str, amount: str) -> None:
    assert parse(text).amount == Decimal(amount)


def test_parse_description_and_date_words() -> None:
    entry = parse("almuerzo en lo de juan ayer 25000")
    assert (entry.description, entry.date, entry.kind) == (
        "Almuerzo en lo de juan",
        dt.date(2026, 6, 14),
        "expense",
    )
    assert parse("taxi anteayer 9000").date == dt.date(2026, 6, 13)


def test_parse_explicit_dates() -> None:
    assert parse("taxi 10/06 9000").date == dt.date(2026, 6, 10)
    assert parse("taxi 10/06/2025 9000").date == dt.date(2025, 6, 10)
    assert parse("taxi 2026-05-02 9000").date == dt.date(2026, 5, 2)
    # Sin año, una fecha futura es del año pasado.
    assert parse("regalo 28/12 100000").date == dt.date(2025, 12, 28)
    # 31/02 no es una fecha: queda como parte de la descripción.
    assert parse("taxi 31/02 9000").date == TODAY


def test_parse_income_category_hint_and_currency() -> None:
    entry = parse("ingreso 3.000.000 sueldo #salario")
    assert (entry.kind, entry.amount, entry.category_hint) == (
        "income",
        Decimal("3000000"),
        "salario",
    )
    usd = parse("usd 10 netflix @7500")
    assert (usd.currency, usd.amount, usd.exchange_rate) == ("USD", Decimal("10"), Decimal("7500"))
    assert parse("netflix 9,99 US$").currency == "USD"
    # Una moneda que no está habilitada es solo parte de la descripción.
    assert parse("eur 10 cafe", extras=[]).currency is None


@pytest.mark.parametrize("text", ["hola", "solo texto", "", "usd cafe", "0 nada"])
def test_parse_errors(text: str) -> None:
    with pytest.raises(EntryError):
        parse(text)


def test_rate_without_currency_is_an_error() -> None:
    with pytest.raises(EntryError, match="moneda"):
        parse("10 netflix @7500")


# --- Conversación ------------------------------------------------------------------------------
@pytest.fixture
def settings() -> Settings:
    chat_bot._history.clear()
    return Settings(
        telegram_bot_token="123:abc",
        telegram_allowed_chat_ids=str(CHAT),
        timezone="America/Asuncion",
        database_url="sqlite://",
    )


def say(session: Session, settings: Settings, text: str, chat: int = CHAT) -> str:
    return chat_bot.handle_text(session, settings, chat, text)


def test_records_an_expense_with_suggested_category(session: Session, settings: Settings) -> None:
    reply = say(session, settings, "25000 almuerzo #restaurantes")
    expense = session.exec(select(Expense)).one()
    assert expense.amount == 25000 and expense.description == "Almuerzo"
    assert session.get(Category, expense.category_id).name == "Restaurantes"
    assert "✅ Gasto registrado" in reply and "25.000 PYG" in reply and "Restaurantes" in reply

    # La próxima vez con la misma descripción, sin #, repite la categoría.
    say(session, settings, "almuerzo 18000")
    last = session.exec(select(Expense).order_by(Expense.id.desc())).first()
    assert last.category_id == expense.category_id


def test_category_falls_back_to_word_in_description_then_otros(
    session: Session, settings: Settings
) -> None:
    say(session, settings, "30000 super transporte")
    say(session, settings, "12000 cosa rara")
    names = [session.get(Category, e.category_id).name for e in session.exec(select(Expense))]
    assert names == ["Transporte", "Otros"]


def test_unknown_category_hint_lists_options(session: Session, settings: Settings) -> None:
    reply = say(session, settings, "5000 algo #inexistente")
    assert reply.startswith("❌") and "Restaurantes" in reply
    assert session.exec(select(Expense)).first() is None


def test_records_income(session: Session, settings: Settings) -> None:
    reply = say(session, settings, "ingreso 3.000.000 sueldo")
    income = session.exec(select(Income)).one()
    assert income.amount == 3_000_000 and "Ingreso registrado" in reply


def test_foreign_currency_needs_a_rate(session: Session, settings: Settings) -> None:
    assert "cotización" in say(session, settings, "usd 10 netflix")
    assert session.exec(select(Expense)).first() is None

    reply = say(session, settings, "usd 10 netflix @7500")
    expense = session.exec(select(Expense)).one()
    assert (expense.currency, expense.exchange_rate) == ("USD", 7500)
    assert "75.000 PYG" in reply

    # Ya hay una cotización guardada: la siguiente no hace falta indicarla.
    say(session, settings, "usd 4 spotify")
    assert session.exec(select(Expense).order_by(Expense.id.desc())).first().exchange_rate == 7500


def test_budget_warning_when_crossing_threshold(session: Session, settings: Settings) -> None:
    salud = session.exec(select(Category.id).where(Category.name == "Salud")).one()
    session.add(Budget(category_id=salud, amount=100_000))
    session.commit()
    assert "presupuesto" not in say(session, settings, "50000 farmacia #salud")
    warn = say(session, settings, "35000 doctor #salud")
    assert "⚠️" in warn and "85 %" in warn
    assert "🚨" in say(session, settings, "30000 análisis #salud")
    # Sin cruzar otro umbral, no repite el aviso.
    assert "presupuesto" not in say(session, settings, "1000 pastillas #salud")


def test_undo_removes_last_entry_per_chat(session: Session, settings: Settings) -> None:
    say(session, settings, "1000 uno")
    say(session, settings, "2000 dos")
    assert "Dos" in say(session, settings, "/deshacer")
    assert [e.description for e in session.exec(select(Expense))] == ["Uno"]
    assert "Uno" in say(session, settings, "/deshacer")
    assert "No hay nada" in say(session, settings, "/deshacer")
    assert "No hay nada" in say(session, settings, "/deshacer", chat=999)


def test_commands(session: Session, settings: Settings) -> None:
    assert "/resumen" in say(session, settings, "/start")
    assert "/ayuda" in say(session, settings, "/ayuda@mi_bot")
    assert "Restaurantes" in say(session, settings, "/categorias")
    assert "No conozco" in say(session, settings, "/foo")
    session.add(
        Expense(amount=50_000, date=TODAY, description="x", category_id=1, is_recurring=False)
    )
    session.commit()
    assert chat_bot.summary(session, settings).startswith("📊")


def test_number_format_by_locale() -> None:
    assert chat_bot.format_number(1234567.5, 2, "es-PY") == "1.234.567,50"
    assert chat_bot.format_number(1234567.5, 2, "en-US") == "1,234,567.50"
    assert chat_bot.format_number(-5000, 0, "es-PY") == "-5.000"


# --- Bucle de Telegram (con una API simulada) ---------------------------------------------------
class FakeTelegram:
    def __init__(self, updates: list[dict]) -> None:
        self.updates = updates
        self.sent: list[dict] = []
        self.polled: list[dict] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content or b"{}")
        if request.url.path.endswith("/getUpdates"):
            self.polled.append(body)
            return httpx.Response(200, json={"ok": True, "result": self.updates})
        if request.url.path.endswith("/sendMessage"):
            self.sent.append(body)
        return httpx.Response(200, json={"ok": True, "result": True})


def message(update_id: int, chat_id: int, text: str | None) -> dict:
    body: dict = {"chat": {"id": chat_id}}
    if text is not None:
        body["text"] = text
    return {"update_id": update_id, "message": body}


def run_poll(session: Session, settings: Settings, fake: FakeTelegram, offset=None):
    async def go():
        transport = httpx.MockTransport(fake.handler)
        async with httpx.AsyncClient(
            base_url="https://telegram.test/bot", transport=transport
        ) as c:
            return await telegram_bot.poll_once(
                c, settings, lambda: nullcontext(session), offset, timeout=0
            )

    return asyncio.run(go())


def test_poll_answers_authorized_chat_and_advances_offset(
    session: Session, settings: Settings
) -> None:
    fake = FakeTelegram([message(10, CHAT, "25000 almuerzo"), message(11, CHAT, None)])
    offset = run_poll(session, settings, fake, offset=5)
    assert offset == 12
    assert fake.polled[0]["offset"] == 5
    assert len(fake.sent) == 1 and "registrado" in fake.sent[0]["text"]
    assert fake.sent[0]["chat_id"] == CHAT
    assert session.exec(select(Expense)).one().description == "Almuerzo"


def test_poll_ignores_unauthorized_chat_but_tells_its_id(
    session: Session, settings: Settings
) -> None:
    fake = FakeTelegram([message(1, 777, "25000 almuerzo")])
    run_poll(session, settings, fake)
    assert session.exec(select(Expense)).first() is None
    assert "777" in fake.sent[0]["text"] and "TELEGRAM_ALLOWED_CHAT_IDS" in fake.sent[0]["text"]


def test_poll_without_allowed_chats_never_records(session: Session, settings: Settings) -> None:
    open_settings = settings.model_copy(update={"telegram_allowed_chat_ids": ""})
    fake = FakeTelegram([message(1, CHAT, "25000 almuerzo")])
    run_poll(session, open_settings, fake)
    assert session.exec(select(Expense)).first() is None


def test_poll_survives_a_processing_error(
    session: Session, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*_a, **_k):
        raise RuntimeError("fallo inesperado")

    monkeypatch.setattr(chat_bot, "handle_text", boom)
    fake = FakeTelegram([message(1, CHAT, "25000 almuerzo")])
    assert run_poll(session, settings, fake) == 2
    assert "Algo salió mal" in fake.sent[0]["text"]


def test_allowed_chat_ids_parsing() -> None:
    assert Settings(telegram_allowed_chat_ids="1, -100200 ,x,").telegram_chat_ids == {1, -100200}
    assert Settings(telegram_allowed_chat_ids="").telegram_chat_ids == set()


# --- Foto de un ticket ---------------------------------------------------------------------------
TICKET = """PANADERIA LA ESPIGA
Fecha 10/06/2026
TOTAL A PAGAR 32.500
"""


@pytest.fixture
def fake_ocr(monkeypatch: pytest.MonkeyPatch) -> list[bytes]:
    from app.services import ocr

    seen: list[bytes] = []
    monkeypatch.setattr(ocr, "is_available", lambda: True)

    def read(image: bytes) -> str:
        seen.append(image)
        return TICKET

    monkeypatch.setattr(ocr, "read_text", read)
    return seen


def photo(update_id: int, chat_id: int, size: int = 1000) -> dict:
    sizes = [{"file_id": "chica", "file_size": 10}, {"file_id": "grande", "file_size": size}]
    return {"update_id": update_id, "message": {"chat": {"id": chat_id}, "photo": sizes}}


class FakePhotos(FakeTelegram):
    def __init__(self, updates: list[dict]) -> None:
        super().__init__(updates)
        self.downloaded: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/getFile"):
            return httpx.Response(200, json={"ok": True, "result": {"file_path": "photos/f1.jpg"}})
        if "/file/bot" in request.url.path:
            self.downloaded.append(request.url.path)
            return httpx.Response(200, content=b"imagen-de-prueba")
        return super().handler(request)


def test_photo_proposes_the_expense_and_waits_for_confirmation(
    session: Session, settings: Settings, fake_ocr: list[bytes]
) -> None:
    fake = FakePhotos([photo(1, CHAT)])
    run_poll(session, settings, fake)
    assert fake_ocr == [b"imagen-de-prueba"]
    assert fake.downloaded == ["/file/bot/photos/f1.jpg"]  # el archivo grande, en /file/bot
    reply = fake.sent[0]["text"]
    assert "32.500" in reply and "10/06/2026" in reply and "Panaderia La Espiga" in reply
    assert "sí" in reply
    assert session.exec(select(Expense)).first() is None  # todavía no se guardó

    assert "registrado" in chat_bot.handle_text(session, settings, CHAT, "Sí")
    expense = session.exec(select(Expense)).one()
    assert (expense.amount, expense.date) == (Decimal(32500), dt.date(2026, 6, 10))
    assert expense.description == "Panaderia La Espiga"


def test_photo_can_be_discarded(
    session: Session, settings: Settings, fake_ocr: list[bytes]
) -> None:
    run_poll(session, settings, FakePhotos([photo(1, CHAT)]))
    assert "descarté" in chat_bot.handle_text(session, settings, CHAT, "no")
    assert session.exec(select(Expense)).first() is None
    # Ya no hay nada pendiente: un «sí» suelto no es un gasto válido.
    assert chat_bot.handle_text(session, settings, CHAT, "sí").startswith("❌")


def test_another_message_replaces_the_pending_ticket(
    session: Session, settings: Settings, fake_ocr: list[bytes]
) -> None:
    run_poll(session, settings, FakePhotos([photo(1, CHAT)]))
    assert "registrado" in chat_bot.handle_text(session, settings, CHAT, "30000 panadería")
    expense = session.exec(select(Expense)).one()
    assert expense.amount == Decimal(30000)
    assert chat_bot.handle_text(session, settings, CHAT, "sí").startswith("❌")  # no quedó nada


def test_commands_keep_the_pending_ticket(
    session: Session, settings: Settings, fake_ocr: list[bytes]
) -> None:
    run_poll(session, settings, FakePhotos([photo(1, CHAT)]))
    chat_bot.handle_text(session, settings, CHAT, "/resumen")
    assert "registrado" in chat_bot.handle_text(session, settings, CHAT, "sí")


def test_photo_without_a_total_asks_for_manual_entry(
    session: Session, settings: Settings, monkeypatch: pytest.MonkeyPatch, fake_ocr: list[bytes]
) -> None:
    from app.services import ocr

    monkeypatch.setattr(ocr, "read_text", lambda _: "texto borroso sin numeros")
    fake = FakePhotos([photo(1, CHAT)])
    run_poll(session, settings, fake)
    assert "No pude encontrar el total" in fake.sent[0]["text"]
    assert chat_bot.handle_text(session, settings, CHAT, "sí").startswith("❌")


def test_photo_from_unauthorized_chat_is_not_downloaded(
    session: Session, settings: Settings, fake_ocr: list[bytes]
) -> None:
    fake = FakePhotos([photo(1, 777)])
    run_poll(session, settings, fake)
    assert fake.downloaded == [] and fake_ocr == []
    assert "TELEGRAM_ALLOWED_CHAT_IDS" in fake.sent[0]["text"]


def test_oversized_photo_is_rejected_without_download(
    session: Session, settings: Settings, fake_ocr: list[bytes]
) -> None:
    fake = FakePhotos([photo(1, CHAT, size=9 * 1024 * 1024)])
    run_poll(session, settings, fake)
    assert fake.downloaded == [] and "8 MB" in fake.sent[0]["text"]


def test_unreadable_photo_gets_an_error_reply(session: Session, settings: Settings) -> None:
    # Sin Tesseract o con un archivo que no es imagen, la respuesta es un error claro.
    reply = chat_bot.handle_photo(session, settings, CHAT, b"no es una imagen")
    assert reply.startswith("❌")
