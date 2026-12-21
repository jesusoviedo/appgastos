"""Exportación de movimientos a CSV, pensada para abrirse en Excel en español."""

import csv
import io
from collections.abc import Iterable, Sequence
from decimal import Decimal

from fastapi import Response

# Una celda que empieza con estos caracteres puede interpretarse como fórmula en Excel.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: str) -> str:
    return f"'{value}" if value.startswith(_FORMULA_PREFIXES) else value


def format_amount(amount: Decimal) -> str:
    """Monto con coma decimal y sin decimales cuando es entero (150000 o 1500,50)."""
    if amount == amount.to_integral_value():
        return str(int(amount))
    return f"{amount:.2f}".replace(".", ",")


def csv_response(filename: str, header: Sequence[str], rows: Iterable[Sequence[str]]) -> Response:
    """CSV con punto y coma y BOM UTF-8, que es lo que Excel en español abre sin asistentes."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(rows)
    return Response(
        content="\ufeff" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def export_filename(prefix: str, start: object, end: object) -> str:
    if start is None and end is None:
        return f"{prefix}.csv"
    return f"{prefix}_{start or 'inicio'}_{end or 'hoy'}.csv"
