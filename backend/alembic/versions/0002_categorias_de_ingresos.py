"""categorías de ingresos

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-20 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "income_category",
        sa.Column("color", sqlmodel.sql.sqltypes.AutoString(length=7), nullable=False),
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_income_category_name"), "income_category", ["name"], unique=True)
    # Los ingresos existentes quedan sin categoría; se asignan desde la app.
    op.add_column("income", sa.Column("category_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_income_category_id"), "income", ["category_id"], unique=False)
    op.create_foreign_key(
        "fk_income_category_id",
        "income",
        "income_category",
        ["category_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("fk_income_category_id", "income", type_="foreignkey")
    op.drop_index(op.f("ix_income_category_id"), table_name="income")
    op.drop_column("income", "category_id")
    op.drop_index(op.f("ix_income_category_name"), table_name="income_category")
    op.drop_table("income_category")
