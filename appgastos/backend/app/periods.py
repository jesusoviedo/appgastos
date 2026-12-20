"""Utilidades para trabajar con periodos mensuales."""

import datetime as dt
from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class Month:
    year: int
    month: int

    def __post_init__(self) -> None:
        if not 1 <= self.month <= 12:
            raise ValueError("El mes debe estar entre 1 y 12")

    @classmethod
    def of(cls, day: dt.date) -> "Month":
        return cls(day.year, day.month)

    @classmethod
    def parse(cls, value: str) -> "Month":
        """Convierte 'YYYY-MM' en un Month."""
        year, month = value.split("-")
        return cls(int(year), int(month))

    @property
    def start(self) -> dt.date:
        return dt.date(self.year, self.month, 1)

    @property
    def end(self) -> dt.date:
        """Primer día del mes siguiente (límite exclusivo)."""
        return self.shift(1).start

    def shift(self, months: int) -> "Month":
        index = self.year * 12 + (self.month - 1) + months
        return Month(index // 12, index % 12 + 1)

    def __str__(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"


def month_range(first: Month, last: Month) -> list[Month]:
    """Lista de meses entre `first` y `last`, ambos incluidos."""
    months: list[Month] = []
    current = first
    while current <= last:
        months.append(current)
        current = current.shift(1)
    return months


def same_day_in_month(day: dt.date, target: Month) -> dt.date:
    """Mismo día del mes en `target`, ajustado al último día si no existe (ej. 31 → 30)."""
    last_day = (target.end - dt.timedelta(days=1)).day
    return dt.date(target.year, target.month, min(day.day, last_day))
