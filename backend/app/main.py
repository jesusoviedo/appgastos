"""Punto de entrada de la API."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse
from sqlmodel import Session

from app.auth import require_auth
from app.auto_recurring import run_auto_recurring
from app.config import get_settings
from app.db import engine
from app.notifier import run_notifier
from app.routers import (
    accounts,
    alerts,
    budgets,
    categories,
    currencies,
    debts,
    expenses,
    goals,
    imports,
    income_categories,
    incomes,
    installments,
    net_worth,
    receipts,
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


def _setup_logging() -> None:
    """Que el bot y la copia automática escriban en la consola del contenedor."""
    log = logging.getLogger("appgastos")
    if log.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s - %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    _setup_logging()
    settings = get_settings()
    with Session(engine) as session:
        ensure_default_categories(session)
        ensure_default_income_categories(session)
        if settings.seed_demo_data and is_empty(session):
            seed_demo_data(session)
    tasks: list[asyncio.Task[None]] = []
    if settings.telegram_bot_token:
        tasks.append(asyncio.create_task(run_bot(settings, lambda: Session(engine))))
        tasks.append(asyncio.create_task(run_notifier(settings, lambda: Session(engine))))
    if settings.auto_copy_recurring:
        tasks.append(asyncio.create_task(run_auto_recurring(settings, lambda: Session(engine))))
    yield
    for task in tasks:
        task.cancel()
    for task in tasks:
        with suppress(asyncio.CancelledError):
            await task


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Pirapire API",
        description="Tu plata, clara y a tiempo: gastos e ingresos personales con proyecciones.",
        version="0.1.0",
        lifespan=lifespan,
        # La documentación se sirve más abajo, detrás del mismo acceso que el resto de la API.
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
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
        goals,
        debts,
        receipts,
        net_worth,
    ):
        app.include_router(module.router, dependencies=[Depends(require_auth)])
    app.include_router(accounts.transfers_router, dependencies=[Depends(require_auth)])
    app.include_router(auth_router.router)

    @app.get("/openapi.json", include_in_schema=False, dependencies=[Depends(require_auth)])
    def openapi_schema() -> dict[str, Any]:
        return app.openapi()

    @app.get("/docs", include_in_schema=False, dependencies=[Depends(require_auth)])
    def swagger_ui() -> HTMLResponse:
        return get_swagger_ui_html(openapi_url="/openapi.json", title=f"{app.title} - Docs")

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
