from typing import Annotated

from fastapi import HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.periods import Month

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"

MonthQuery = Annotated[str, Query(pattern=MONTH_PATTERN, examples=["2026-12"])]
OptionalMonthQuery = Annotated[str | None, Query(pattern=MONTH_PATTERN, examples=["2026-12"])]


def parse_month(value: str) -> Month:
    try:
        return Month.parse(value)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


def commit_category(session: Session) -> None:
    """Confirma los cambios de una categoría; el nombre es único."""
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ya existe una categoría con ese nombre"
        ) from exc


def escape_like(text: str) -> str:
    """Escapa los comodines de LIKE para buscar el texto tal cual (con escape='\\')."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
