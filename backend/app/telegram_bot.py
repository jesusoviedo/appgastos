"""Bot de Telegram: sondea mensajes nuevos (long polling) y los convierte en movimientos.

Corre dentro del backend como una tarea de fondo, así que no necesita un puerto público ni un
webhook: solo salida a internet hacia api.telegram.org.
"""

import asyncio
import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

import httpx
from sqlmodel import Session

from app.config import Settings
from app.services import chat_bot

logger = logging.getLogger("appgastos.telegram")

POLL_TIMEOUT = 30
RETRY_SECONDS = 10
MAX_PHOTO_BYTES = 8 * 1024 * 1024

SessionOpener = Callable[[], AbstractContextManager[Session]]


def _answer(open_session: SessionOpener, settings: Settings, chat_id: int, text: str) -> str:
    if chat_id not in settings.telegram_chat_ids:
        return chat_bot.unauthorized_reply(chat_id)
    with open_session() as session:
        return chat_bot.handle_text(session, settings, chat_id, text)


def _answer_photo(
    open_session: SessionOpener, settings: Settings, chat_id: int, image: bytes
) -> str:
    with open_session() as session:
        return chat_bot.handle_photo(session, settings, chat_id, image)


def _photo_file_id(message: dict[str, Any]) -> tuple[str, int] | None:
    """Id y tamaño de la foto (la de mayor resolución) o de una imagen enviada como archivo."""
    photos = message.get("photo")
    if photos:
        best = photos[-1]
        return best["file_id"], best.get("file_size", 0)
    document = message.get("document") or {}
    if str(document.get("mime_type", "")).startswith("image/"):
        return document["file_id"], document.get("file_size", 0)
    return None


async def _download(client: httpx.AsyncClient, file_id: str) -> bytes:
    info = await client.post("/getFile", json={"file_id": file_id})
    info.raise_for_status()
    path = info.json()["result"]["file_path"]
    # Los archivos se bajan de /file/bot<token>/..., no de /bot<token>/...
    file_base = str(client.base_url).replace("/bot", "/file/bot", 1).rstrip("/")
    response = await client.get(f"{file_base}/{path}")
    response.raise_for_status()
    return response.content


async def _reply_to_photo(
    client: httpx.AsyncClient,
    settings: Settings,
    open_session: SessionOpener,
    chat_id: int,
    photo: tuple[str, int],
) -> str:
    if chat_id not in settings.telegram_chat_ids:
        return chat_bot.unauthorized_reply(chat_id)
    file_id, size = photo
    if size > MAX_PHOTO_BYTES:
        return "❌ La foto pesa más de 8 MB. Mandala más chica."
    try:
        image = await _download(client, file_id)
    except httpx.HTTPError:
        return "❌ No pude bajar la foto desde Telegram. Probá de nuevo."
    return await asyncio.to_thread(_answer_photo, open_session, settings, chat_id, image)


async def poll_once(
    client: httpx.AsyncClient,
    settings: Settings,
    open_session: SessionOpener,
    offset: int | None,
    timeout: int = POLL_TIMEOUT,
) -> int | None:
    """Pide los mensajes nuevos, contesta cada uno y devuelve el siguiente `offset`."""
    response = await client.post(
        "/getUpdates",
        json={"offset": offset, "timeout": timeout, "allowed_updates": ["message"]},
        timeout=timeout + 15,
    )
    response.raise_for_status()
    updates: list[dict[str, Any]] = response.json().get("result", [])
    for update in updates:
        offset = update["update_id"] + 1
        message = update.get("message") or {}
        text, chat = message.get("text"), message.get("chat") or {}
        photo = _photo_file_id(message)
        if "id" not in chat or not (text or photo):
            continue
        try:
            if photo and not text:
                reply = await _reply_to_photo(client, settings, open_session, chat["id"], photo)
            else:
                reply = await asyncio.to_thread(_answer, open_session, settings, chat["id"], text)
        except Exception:
            logger.exception("Error al procesar un mensaje")
            reply = "❌ Algo salió mal al guardar el mensaje. Probá de nuevo en un rato."
        await client.post("/sendMessage", json={"chat_id": chat["id"], "text": reply})
    return offset


async def run_bot(
    settings: Settings,
    open_session: SessionOpener,
    transport: httpx.AsyncBaseTransport | None = None,
    base_url: str | None = None,
) -> None:
    """Sondea hasta que se cancele la tarea. Los errores de red se reintentan."""
    # El token va en la URL: que httpx no la escriba en los logs.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    url = base_url or f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    offset: int | None = None
    async with httpx.AsyncClient(base_url=url, transport=transport) as client:
        try:
            # Con un webhook configurado, getUpdates falla: se lo saca.
            await client.post("/deleteWebhook")
        except httpx.HTTPError:
            logger.warning("No se pudo contactar a Telegram; se reintenta")
        logger.info(
            "Bot de Telegram activo (%d chat(s) autorizado(s))", len(settings.telegram_chat_ids)
        )
        while True:
            try:
                offset = await poll_once(client, settings, open_session, offset)
            except asyncio.CancelledError:
                raise
            except httpx.HTTPStatusError as exc:
                # Sin la URL, que lleva el token.
                logger.error(
                    "Telegram respondió %s; ¿el token es correcto?", exc.response.status_code
                )
                await asyncio.sleep(RETRY_SECONDS * 6)
            except httpx.HTTPError as exc:
                logger.warning("Sin conexión con Telegram (%s); se reintenta", type(exc).__name__)
                await asyncio.sleep(RETRY_SECONDS)
