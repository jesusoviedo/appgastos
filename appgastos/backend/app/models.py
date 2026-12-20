"""Modelos de base de datos y esquemas de la API."""

import datetime as dt
import re
from decimal import Decimal
from typing import Annotated

from pydantic import PlainSerializer, field_validator
from sqlmodel import Field, Relationship, SQLModel

# Montos: se guardan como NUMERIC(14, 2) y se envían al frontend como número JSON.
Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _check_name(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if not value:
        raise ValueError("El nombre no puede estar vacío")
    return value


def _check_color(value: str | None) -> str | None:
    if value is not None and not HEX_COLOR_RE.match(value):
        raise ValueError("El color debe tener formato hexadecimal, por ejemplo #5470c6")
    return value


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


# ---------------------------------------------------------------------------
# Categorías
# ---------------------------------------------------------------------------
class CategoryBase(SQLModel):
    name: str = Field(min_length=1, max_length=60)
    color: str = Field(default="#5470c6", max_length=7)
    description: str | None = Field(default=None, max_length=255)

    _name = field_validator("name")(_check_name)
    _color = field_validator("color")(_check_color)


class Category(CategoryBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=60, unique=True, index=True)
    created_at: dt.datetime = Field(default_factory=utcnow)

    expenses: list["Expense"] = Relationship(back_populates="category")


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    color: str | None = Field(default=None, max_length=7)
    description: str | None = Field(default=None, max_length=255)

    _name = field_validator("name")(_check_name)
    _color = field_validator("color")(_check_color)


class CategoryRead(CategoryBase):
    id: int


# ---------------------------------------------------------------------------
# Gastos
# ---------------------------------------------------------------------------
class ExpenseBase(SQLModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    date: dt.date = Field(index=True)
    description: str = Field(min_length=1, max_length=255)
    category_id: int = Field(foreign_key="category.id", index=True, ondelete="RESTRICT")
    is_recurring: bool = Field(
        default=False,
        description="Gasto frecuente: se repite todos los meses (alquiler, servicios, etc.)",
    )


class Expense(ExpenseBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: dt.datetime = Field(default_factory=utcnow)

    category: Category | None = Relationship(back_populates="expenses")


class ExpenseCreate(ExpenseBase):
    pass


class ExpenseUpdate(SQLModel):
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    date: dt.date | None = None
    description: str | None = Field(default=None, min_length=1, max_length=255)
    category_id: int | None = None
    is_recurring: bool | None = None


class ExpenseRead(ExpenseBase):
    id: int
    amount: Money


# ---------------------------------------------------------------------------
# Ingresos
# ---------------------------------------------------------------------------
class IncomeBase(SQLModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    date: dt.date = Field(index=True)
    description: str = Field(min_length=1, max_length=255)
    is_recurring: bool = Field(
        default=True,
        description="Ingreso fijo mensual (salario, alquiler cobrado, etc.)",
    )


class Income(IncomeBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: dt.datetime = Field(default_factory=utcnow)


class IncomeCreate(IncomeBase):
    pass


class IncomeUpdate(SQLModel):
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    date: dt.date | None = None
    description: str | None = Field(default=None, min_length=1, max_length=255)
    is_recurring: bool | None = None


class IncomeRead(IncomeBase):
    id: int
    amount: Money
