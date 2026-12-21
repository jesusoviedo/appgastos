"""Categorías por defecto y datos de ejemplo.

Uso:
    python -m app.seed            # carga datos de ejemplo si la base está vacía
    python -m app.seed --reset    # borra todo y vuelve a cargar los datos de ejemplo
"""

import argparse
import datetime as dt
import random
from decimal import Decimal

from sqlalchemy import delete, func
from sqlmodel import Session, select

from app.models import Category, Expense, Income, IncomeCategory
from app.periods import Month, same_day_in_month

DEFAULT_CATEGORIES: list[tuple[str, str, str]] = [
    ("Vivienda", "#5470c6", "Alquiler, expensas, mantenimiento"),
    ("Servicios", "#91cc75", "Electricidad, agua, internet, telefonía"),
    ("Supermercado", "#fac858", "Compras de comida y limpieza"),
    ("Transporte", "#ee6666", "Combustible, pasajes, mantenimiento del auto"),
    ("Salud", "#73c0de", "Seguro médico, farmacia, consultas"),
    ("Educación", "#3ba272", "Colegio, cursos, libros"),
    ("Restaurantes", "#fc8452", "Comidas fuera de casa y delivery"),
    ("Entretenimiento", "#9a60b4", "Salidas, suscripciones, hobbies"),
    ("Ropa", "#ea7ccc", "Vestimenta y calzado"),
    ("Otros", "#7f7f7f", "Gastos varios"),
]


DEFAULT_INCOME_CATEGORIES: list[tuple[str, str, str]] = [
    ("Salario", "#2e9e5b", "Sueldo, aguinaldo y bonos"),
    ("Freelance", "#5470c6", "Trabajos por cuenta propia"),
    ("Inversiones", "#fac858", "Intereses, dividendos y alquileres cobrados"),
    ("Otros ingresos", "#7f7f7f", "Ventas, regalos y otros"),
]


def ensure_default_categories(session: Session) -> None:
    """Crea las categorías por defecto si todavía no hay ninguna."""
    if session.exec(select(func.count()).select_from(Category)).one():
        return
    for name, color, description in DEFAULT_CATEGORIES:
        session.add(Category(name=name, color=color, description=description))
    session.commit()


def ensure_default_income_categories(session: Session) -> None:
    """Crea las categorías de ingresos por defecto si todavía no hay ninguna."""
    if session.exec(select(func.count()).select_from(IncomeCategory)).one():
        return
    for name, color, description in DEFAULT_INCOME_CATEGORIES:
        session.add(IncomeCategory(name=name, color=color, description=description))
    session.commit()


def is_empty(session: Session) -> bool:
    expenses = session.exec(select(func.count()).select_from(Expense)).one()
    incomes = session.exec(select(func.count()).select_from(Income)).one()
    return expenses == 0 and incomes == 0


def _money(value: float) -> Decimal:
    # Guaraníes: redondeo a la centena.
    return Decimal(round(value, -2))


def seed_demo_data(session: Session, months: int = 26, today: dt.date | None = None) -> None:
    """Genera `months` meses de movimientos hasta el mes actual (incluido)."""
    ensure_default_categories(session)
    ensure_default_income_categories(session)
    cats = {c.name: c.id for c in session.exec(select(Category))}
    income_cats = {c.name: c.id for c in session.exec(select(IncomeCategory))}
    rng = random.Random(42)
    today = today or dt.date.today()
    current = Month.of(today)
    first = current.shift(-(months - 1))

    for i in range(months):
        month = first.shift(i)
        inflation = 1.04 ** (i / 12)  # ~4 % anual
        summer = month.month in (12, 1, 2)

        def add(
            name: str,
            base: float,
            day: int,
            desc: str,
            recurring: bool,
            noise: float = 0.0,
            month: Month = month,
            inflation: float = inflation,
        ) -> None:
            amount = base * inflation * (1 + rng.uniform(-noise, noise))
            date = same_day_in_month(dt.date(2000, 1, day), month)
            if date > today:  # no inventar gastos futuros en el mes actual
                return
            session.add(
                Expense(
                    amount=_money(amount),
                    date=date,
                    description=desc,
                    category_id=cats[name],
                    is_recurring=recurring,
                )
            )

        # Ingresos
        session.add(
            Income(
                amount=_money(9_500_000 * (1.05 ** (i // 12))),
                date=month.start,
                description="Salario",
                is_recurring=True,
                category_id=income_cats["Salario"],
            )
        )
        if month.month == 12 and same_day_in_month(dt.date(2000, 1, 20), month) <= today:
            session.add(
                Income(
                    amount=_money(9_500_000 * (1.05 ** (i // 12))),
                    date=same_day_in_month(dt.date(2000, 1, 20), month),
                    description="Aguinaldo",
                    is_recurring=False,
                    category_id=income_cats["Salario"],
                )
            )
        if rng.random() < 0.3 and same_day_in_month(dt.date(2000, 1, 15), month) <= today:
            session.add(
                Income(
                    amount=_money(rng.uniform(500_000, 1_500_000)),
                    date=same_day_in_month(dt.date(2000, 1, 15), month),
                    description="Trabajo freelance",
                    is_recurring=False,
                    category_id=income_cats["Freelance"],
                )
            )

        # Gastos frecuentes
        add("Vivienda", 3_000_000, 5, "Alquiler", True)
        add("Servicios", 650_000 if summer else 420_000, 10, "ANDE (electricidad)", True, 0.1)
        add("Servicios", 120_000, 10, "ESSAP (agua)", True, 0.05)
        add("Servicios", 250_000, 12, "Internet y TV", True)
        add("Salud", 750_000, 8, "Seguro médico", True)
        if month.month not in (1, 2):
            add("Educación", 900_000, 6, "Cuota del colegio", True)
        add("Entretenimiento", 95_000, 15, "Streaming", True)

        # Gastos variables
        for week in range(4):
            add("Supermercado", 520_000, 3 + week * 7, "Supermercado", False, 0.25)
        add("Transporte", 750_000, 14, "Combustible", False, 0.2)
        for _ in range(rng.randint(2, 5)):
            add("Restaurantes", 180_000, rng.randint(1, 28), "Salida a comer", False, 0.4)
        if summer or rng.random() < 0.3:
            add("Ropa", 600_000 if month.month == 12 else 350_000, 18, "Ropa", False, 0.3)
        if rng.random() < 0.35:
            add("Salud", 250_000, 21, "Farmacia", False, 0.5)
        if month.month == 2:
            add("Educación", 1_200_000, 20, "Útiles y uniformes", False, 0.1)
        if month.month == 12:
            add("Otros", 1_500_000, 22, "Regalos de Navidad", False, 0.2)

    session.commit()


def main() -> None:
    from app.db import engine

    parser = argparse.ArgumentParser(description="Carga datos de ejemplo en la base")
    parser.add_argument("--reset", action="store_true", help="Borra todos los movimientos antes")
    parser.add_argument("--months", type=int, default=26, help="Meses de historia a generar")
    args = parser.parse_args()

    with Session(engine) as session:
        if args.reset:
            session.exec(delete(Expense))
            session.exec(delete(Income))
            session.commit()
        if not is_empty(session):
            print("La base ya tiene movimientos; usá --reset para reemplazarlos.")
            return
        seed_demo_data(session, months=args.months)
        print(f"Datos de ejemplo cargados ({args.months} meses).")


if __name__ == "__main__":
    main()
