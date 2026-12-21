"""Sugerencias de descripciones a partir de los movimientos ya cargados."""

from collections.abc import Iterable
from typing import Protocol

from app.models import Suggestion


class _Entry(Protocol):
    description: str
    category_id: int | None
    amount: object
    is_recurring: bool


def build_suggestions(rows: Iterable[_Entry], query: str, limit: int) -> list[Suggestion]:
    """Agrupa por descripción (sin distinguir mayúsculas) usando el movimiento más reciente.

    `rows` debe venir del más nuevo al más viejo. Primero van las descripciones que empiezan con
    `query`, luego las más usadas; a igualdad, las más recientes.
    """
    needle = query.strip().lower()
    groups: dict[str, Suggestion] = {}
    for row in rows:
        key = row.description.strip().lower()
        if key in groups:
            groups[key].uses += 1
            continue
        groups[key] = Suggestion(
            description=row.description.strip(),
            category_id=row.category_id,
            amount=row.amount,  # type: ignore[arg-type]
            is_recurring=row.is_recurring,
            uses=1,
        )
    ranked = sorted(
        groups.items(), key=lambda item: (not item[0].startswith(needle), -item[1].uses)
    )
    return [suggestion for _, suggestion in ranked[:limit]]
