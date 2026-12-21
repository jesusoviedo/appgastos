"""Etiquetas de gastos: normalización y alta automática."""

import re

from sqlalchemy import func
from sqlmodel import Session, select

from app.models import Tag

MAX_TAG_LENGTH = 40


def normalize_tag_name(name: str) -> str:
    """Quita el # inicial y los espacios de más."""
    return re.sub(r"\s+", " ", name.strip().lstrip("#")).strip()[:MAX_TAG_LENGTH]


def resolve_tags(session: Session, names: list[str]) -> list[Tag]:
    """Devuelve las etiquetas con esos nombres (sin distinguir mayúsculas), creando las nuevas."""
    wanted: dict[str, str] = {}
    for name in names:
        clean = normalize_tag_name(name)
        if clean:
            wanted.setdefault(clean.lower(), clean)
    if not wanted:
        return []
    existing = {
        t.name.lower(): t
        for t in session.exec(select(Tag).where(func.lower(Tag.name).in_(list(wanted))))
    }
    tags: list[Tag] = []
    for key, clean in wanted.items():
        tag = existing.get(key)
        if tag is None:
            tag = Tag(name=clean)
            session.add(tag)
        tags.append(tag)
    return tags
