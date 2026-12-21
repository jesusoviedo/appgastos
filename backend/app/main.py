"""Punto de entrada de la API."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session

from app.auth import require_auth
from app.config import get_settings
from app.db import engine
from app.routers import (
    accounts,
    alerts,
    budgets,
    categories,
    currencies,
    expenses,
    imports,
    income_categories,
    incomes,
    installments,
    reports,
    tags,
)
from app.routers import auth as auth_router
from app.seed import (
    ensure_default_categories,
    ensure_default_income_categories,
    is_empty,
    seed_demo_data,
)
from app.telegram_bot import run_bot


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    with Session(engine) as session:
        ensure_default_categories(session)
        ensure_default_income_categories(session)
        if settings.seed_demo_data and is_empty(session):
            seed_demo_data(session)
    bot = None
    if settings.telegram_bot_token:
        bot = asyncio.create_task(run_bot(settings, lambda: Session(engine)))
    yield
    if bot:
        bot.cancel()
        with suppress(asyncio.CancelledError):
            await bot


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AppGastos API",
        description="Gestión de gastos e ingresos personales con proyecciones.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for module in (
        categories,
        income_categories,
        expenses,
        incomes,
        reports,
        budgets,
        accounts,
        tags,
        installments,
        imports,
        currencies,
        alerts,
    ):
        app.include_router(module.router, dependencies=[Depends(require_auth)])
    app.include_router(accounts.transfers_router, dependencies=[Depends(require_auth)])
    app.include_router(auth_router.router)

    @app.get("/api/health", tags=["Sistema"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/config", tags=["Sistema"])
    def config() -> dict[str, str | int | list[str]]:
        """Moneda y formato que usa el frontend para mostrar montos."""
        return {
            "currency_code": settings.currency_code,
            "currency_decimals": settings.currency_decimals,
            "locale": settings.locale,
            "extra_currencies": settings.extra_currency_list,
        }

    return app


app = create_app()
