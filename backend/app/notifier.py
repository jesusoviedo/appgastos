"""Envía los avisos del bot (alertas nuevas, resumen semanal, recordatorio) cada 15 minutos.

Qué mandar lo decide `services/notifications.py`; acá solo se envía y, si Telegram lo aceptó, se
anota para no repetirlo. Si el envío falla, se reintenta en la vuelta siguiente.
"""

import asyncio
import logging

import httpx

from app.config import Settings
from app.services import notifications
from app.telegram_bot import SessionOpener

logger = logging.getLogger("appgastos.notifier")

CHECK_SECONDS = 15 * 60


async def send_due(
    client: httpx.AsyncClient, settings: Settings, open_session: SessionOpener
) -> int:
    """Manda lo pendiente y devuelve cuántos mensajes salieron."""

    def compute() -> list[notifications.Outgoing]:
        with open_session() as session:
            return notifications.due_messages(session, settings, settings.now())

    def mark(keys: list[str]) -> None:
        with open_session() as session:
            notifications.mark_sent(session, keys)

    sent = 0
    for message in await asyncio.to_thread(compute):
        try:
            response = await client.post(
                "/sendMessage", json={"chat_id": message.chat_id, "text": message.text}
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("No se pudo enviar un aviso (%s); se reintenta", type(exc).__name__)
            continue
        await asyncio.to_thread(mark, message.keys)
        sent += 1
    return sent


async def run_notifier(
    settings: Settings,
    open_session: SessionOpener,
    transport: httpx.AsyncBaseTransport | None = None,
    base_url: str | None = None,
) -> None:
    """Revisa cada 15 minutos hasta que se cancele la tarea."""
    logging.getLogger("httpx").setLevel(logging.WARNING)  # la URL lleva el token
    url = base_url or f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    logger.info(
        "Avisos de Telegram activos (de %d a %d h)",
        settings.telegram_notify_hour,
        settings.telegram_quiet_hour,
    )
    async with httpx.AsyncClient(base_url=url, transport=transport, timeout=30) as client:
        while True:
            try:
                sent = await send_due(client, settings, open_session)
                if sent:
                    logger.info("%d aviso(s) enviado(s)", sent)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Error al preparar los avisos")
            await asyncio.sleep(CHECK_SECONDS)
