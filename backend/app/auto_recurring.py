"""Copia automática de los gastos e ingresos frecuentes al empezar cada mes.

Reutiliza la misma lógica que la copia manual (no duplica lo que ya está cargado). Queda un registro
por mes en `job_run`: si borrás algo de lo copiado, no se vuelve a crear.
"""

import asyncio
import logging
from dataclasses import dataclass

from sqlmodel import Session

from app.config import Settings
from app.models import JobRun
from app.periods import Month
from app.routers import expenses, incomes
from app.telegram_bot import SessionOpener

logger = logging.getLogger("appgastos.recurring")

CHECK_SECONDS = 3600


@dataclass
class AutoCopyResult:
    month: str
    expenses: int
    incomes: int


def run_once(session: Session, settings: Settings) -> AutoCopyResult | None:
    """Hace la copia del mes en curso si corresponde; devuelve None si no tocaba."""
    today = settings.today()
    if today.day < settings.auto_copy_day:
        return None
    month = Month.of(today)
    key = f"recurring:{month}"
    if session.get(JobRun, key) is not None:
        return None
    created_expenses = expenses.copy_recurring_expenses(str(month), None, session)
    created_incomes = incomes.copy_recurring_incomes(str(month), None, session)
    session.add(JobRun(key=key))
    session.commit()
    return AutoCopyResult(str(month), len(created_expenses), len(created_incomes))


async def run_auto_recurring(settings: Settings, open_session: SessionOpener) -> None:
    """Revisa cada hora si hay que copiar los frecuentes del mes, hasta que se cancele."""

    def check() -> AutoCopyResult | None:
        with open_session() as session:
            return run_once(session, settings)

    logger.info("Copia automática de frecuentes activa (desde el día %d)", settings.auto_copy_day)
    while True:
        try:
            result = await asyncio.to_thread(check)
            if result is not None:
                logger.info(
                    "Frecuentes de %s: %d gasto(s) y %d ingreso(s) copiados",
                    result.month,
                    result.expenses,
                    result.incomes,
                )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("No se pudieron copiar los frecuentes")
        await asyncio.sleep(CHECK_SECONDS)
