from typing import Any

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.config import get_settings
from app.db import get_session
from app.periods import Month
from app.routers.common import OptionalMonthQuery, parse_month
from app.services.alerts import build_alerts

router = APIRouter(prefix="/api/alerts", tags=["Alertas"])


@router.get("")
def list_alerts(
    month: OptionalMonthQuery = None, session: Session = Depends(get_session)
) -> dict[str, Any]:
    """Alertas del mes (por defecto el actual): presupuestos, gastos inusuales y proyección."""
    period = parse_month(month) if month else Month.of(get_settings().today())
    return {"period": str(period), "items": build_alerts(session, period)}
