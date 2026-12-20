import datetime as dt

import pytest

from app.periods import Month, month_range, same_day_in_month


def test_shift_crosses_years() -> None:
    assert Month(2026, 1).shift(-1) == Month(2025, 12)
    assert Month(2026, 12).shift(1) == Month(2027, 1)
    assert Month(2026, 3).shift(-12) == Month(2025, 3)


def test_bounds() -> None:
    month = Month.parse("2024-02")
    assert month.start == dt.date(2024, 2, 1)
    assert month.end == dt.date(2024, 3, 1)
    assert str(month) == "2024-02"


def test_invalid_month() -> None:
    with pytest.raises(ValueError):
        Month(2026, 13)


def test_month_range_inclusive() -> None:
    assert [str(m) for m in month_range(Month(2025, 11), Month(2026, 2))] == [
        "2025-11",
        "2025-12",
        "2026-01",
        "2026-02",
    ]


def test_same_day_clamps_to_month_end() -> None:
    assert same_day_in_month(dt.date(2026, 1, 31), Month(2026, 2)) == dt.date(2026, 2, 28)
