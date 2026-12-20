from typing import Annotated

from fastapi import HTTPException, Query, status

from app.periods import Month

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"

MonthQuery = Annotated[str, Query(pattern=MONTH_PATTERN, examples=["2026-12"])]
OptionalMonthQuery = Annotated[str | None, Query(pattern=MONTH_PATTERN, examples=["2026-12"])]


def parse_month(value: str) -> Month:
    try:
        return Month.parse(value)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
