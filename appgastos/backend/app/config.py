"""Configuración de la aplicación, leída de variables de entorno o de un archivo .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://appgastos:appgastos@localhost:5432/appgastos"

    # Moneda por defecto: guaraníes paraguayos, sin decimales.
    currency_code: str = "PYG"
    currency_decimals: int = 0
    locale: str = "es-PY"

    # Orígenes permitidos para CORS (útil cuando el frontend corre con `npm run dev`).
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:8080"]

    # Si es True, carga datos de ejemplo al iniciar cuando la base está vacía.
    seed_demo_data: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
