"""Configuración de la aplicación, leída de variables de entorno o de un archivo .env."""

import datetime as dt
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://appgastos:appgastos@localhost:5432/appgastos"

    # Moneda por defecto: guaraníes paraguayos, sin decimales.
    currency_code: str = "PYG"
    currency_decimals: int = 0
    locale: str = "es-PY"
    # Otras monedas en las que se pueden cargar movimientos (códigos separados por coma).
    extra_currencies: str = "USD"

    # Orígenes permitidos para CORS (útil cuando el frontend corre con `npm run dev`).
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:8080"]

    # Acceso: con AUTH_PASSWORD definida, toda la API pide iniciar sesión. Vacía = sin acceso
    # restringido (pensado solo para uso local).
    auth_username: str = "admin"
    auth_password: str = ""
    auth_session_days: int = 30

    # Bot de Telegram para cargar gastos por mensaje. Sin token queda desactivado.
    telegram_bot_token: str = ""
    # IDs de chat autorizados (separados por coma). Sin ninguno, el bot solo informa el ID.
    telegram_allowed_chat_ids: str = ""

    # Copia sola los gastos e ingresos frecuentes del mes anterior, una vez por mes, a partir de
    # este día. Lo que borres después no se vuelve a crear.
    auto_copy_recurring: bool = False
    auto_copy_day: int = Field(default=1, ge=1, le=28)

    # Avisos del bot (cada chat los maneja con /avisos): solo se envían entre estas horas, en
    # TIMEZONE. El recordatorio sale tras estos días sin cargar nada.
    telegram_notify_hour: int = Field(default=9, ge=0, le=23)
    telegram_quiet_hour: int = Field(default=22, ge=1, le=24)
    telegram_reminder_days: int = Field(default=3, ge=1, le=60)

    # Si es True, carga datos de ejemplo al iniciar cuando la base está vacía.
    seed_demo_data: bool = False

    # Zona horaria para "hoy" (el contenedor corre en UTC).
    timezone: str = "America/Asuncion"

    def now(self) -> dt.datetime:
        """Fecha y hora actuales en TIMEZONE (con zona)."""
        try:
            return dt.datetime.now(ZoneInfo(self.timezone))
        except ZoneInfoNotFoundError:
            return dt.datetime.now().astimezone()

    def today(self) -> dt.date:
        return self.now().date()

    @property
    def auth_enabled(self) -> bool:
        return bool(self.auth_password)

    @property
    def telegram_chat_ids(self) -> set[int]:
        ids = set()
        for part in self.telegram_allowed_chat_ids.split(","):
            part = part.strip()
            if part.lstrip("-").isdigit():
                ids.add(int(part))
        return ids

    @property
    def extra_currency_list(self) -> list[str]:
        """Monedas extra en mayúsculas, sin repetir y sin la moneda principal."""
        codes = [c.strip().upper() for c in self.extra_currencies.split(",") if c.strip()]
        return [c for c in dict.fromkeys(codes) if c != self.currency_code.upper()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
