from typing import Annotated

from fastapi import Header, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.periods import Month

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"

MonthQuery = Annotated[str, Query(pattern=MONTH_PATTERN, examples=["2026-12"])]
OptionalMonthQuery = Annotated[str | None, Query(pattern=MONTH_PATTERN, examples=["2026-12"])]

IdempotencyKey = Annotated[
    str | None,
    Header(
        alias="Idempotency-Key",
        min_length=8,
        max_length=64,
        description="Identifica el envío: si se repite, devuelve el registro ya creado",
    ),
]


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


def create_once[T](session: Session, model: type[T], key: str | None, record: T) -> T:
    """Guarda `record`; con `key` repetida devuelve el que ya existía (reintento de un envío)."""
    if key is None:
        session.add(record)
        session.commit()
        session.refresh(record)
        return record
    record.client_id = key  # type: ignore[attr-defined]
    existing = session.exec(select(model).where(model.client_id == key)).first()  # type: ignore[attr-defined]
    if existing is not None:
        return existing
    session.add(record)
    try:
        session.commit()
    except IntegrityError:
        # Dos envíos con la misma clave a la vez: gana el primero.
        session.rollback()
        existing = session.exec(select(model).where(model.client_id == key)).first()  # type: ignore[attr-defined]
        if existing is None:
            raise
        return existing
    session.refresh(record)
    return record
