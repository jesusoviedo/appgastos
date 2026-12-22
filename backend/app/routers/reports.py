import datetime as dt
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response
from sqlmodel import Session

from app.config import get_settings
from app.db import get_session
from app.periods import Month
from app.routers.common import MonthQuery, OptionalMonthQuery, parse_month
from app.services import projection, reports
from app.services.pdf_report import build_monthly_pdf

router = APIRouter(prefix="/api/reports", tags=["Reportes"])


@router.get("/monthly")
def monthly(month: MonthQuery, session: Session = Depends(get_session)) -> dict[str, Any]:
    """Resumen de un mes, comparado con el mes anterior y con el mismo mes del año anterior."""
    return reports.monthly_report(session, parse_month(month))


@router.get("/monthly.pdf")
def monthly_pdf(month: MonthQuery, session: Session = Depends(get_session)) -> Response:
    """El resumen del mes como informe PDF descargable."""
    period = parse_month(month)
    pdf = build_monthly_pdf(session, get_settings(), period)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="informe-{period}.pdf"'},
    )


@router.get("/yearly")
def yearly(
    year: Annotated[int, Query(ge=1900, le=2200)], session: Session = Depends(get_session)
) -> dict[str, Any]:
    """Resumen anual mes a mes, por categoría y comparado con el año anterior."""
    return reports.yearly_report(session, year)


@router.get("/trend")
def trend(
    month: MonthQuery,
    months: Annotated[int, Query(ge=1, le=120)] = 12,
    session: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    """Ingresos, gastos y balance de los últimos N meses hasta `month`."""
    return reports.trend(session, parse_month(month), months)


@router.get("/compare")
def compare(
    period: MonthQuery, base: MonthQuery, session: Session = Depends(get_session)
) -> dict[str, Any]:
    """Compara dos meses cualesquiera: `period` contra `base`."""
    return reports.compare_periods(session, parse_month(period), parse_month(base))


@router.get("/projection")
def project(
    months: Annotated[int, Query(ge=1, le=60, description="Cantidad de meses a proyectar")] = 6,
    start: OptionalMonthQuery = None,
    history_months: Annotated[int, Query(ge=3, le=120)] = 36,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Proyección de gastos, ingresos y balance para los próximos N meses.

    Por defecto arranca en el mes actual y usa como historia los meses anteriores.
    """
    first = parse_month(start) if start else Month.of(dt.date.today())
    return projection.project(session, months, first, history_months)
