"""presupuestos, cuentas, transferencias, etiquetas, cuotas y monedas

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-21 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Cuentas y transferencias
    op.create_table(
        "account",
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("color", sqlmodel.sql.sqltypes.AutoString(length=7), nullable=False),
        sa.Column("initial_balance", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_account_name"), "account", ["name"], unique=True)
    op.create_table(
        "transfer",
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("from_account_id", sa.Integer(), nullable=False),
        sa.Column("to_account_id", sa.Integer(), nullable=False),
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["from_account_id"], ["account.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["to_account_id"], ["account.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_transfer_date"), "transfer", ["date"], unique=False)
    op.create_index(op.f("ix_transfer_from_account_id"), "transfer", ["from_account_id"])
    op.create_index(op.f("ix_transfer_to_account_id"), "transfer", ["to_account_id"])

    # Presupuestos
    op.create_table(
        "budget",
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["category.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_budget_category_id"), "budget", ["category_id"], unique=True)

    # Etiquetas
    op.create_table(
        "tag",
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_tag_name"), "tag", ["name"], unique=True)

    # Compras en cuotas
    op.create_table(
        "installment_plan",
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=True),
        sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=3), nullable=True),
        sa.Column("exchange_rate", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["account.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["category_id"], ["category.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )

    # Gastos: cuenta, moneda y cuotas
    op.add_column("expense", sa.Column("account_id", sa.Integer(), nullable=True))
    op.add_column(
        "expense", sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=3), nullable=True)
    )
    op.add_column(
        "expense", sa.Column("exchange_rate", sa.Numeric(precision=18, scale=6), nullable=True)
    )
    op.add_column("expense", sa.Column("installment_plan_id", sa.Integer(), nullable=True))
    op.add_column("expense", sa.Column("installment_number", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_expense_account_id"), "expense", ["account_id"])
    op.create_index(op.f("ix_expense_installment_plan_id"), "expense", ["installment_plan_id"])
    op.create_foreign_key(
        "fk_expense_account_id", "expense", "account", ["account_id"], ["id"], ondelete="RESTRICT"
    )
    op.create_foreign_key(
        "fk_expense_installment_plan_id",
        "expense",
        "installment_plan",
        ["installment_plan_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # Etiquetas de cada gasto (después de crear las columnas de expense)
    op.create_table(
        "expense_tag",
        sa.Column("expense_id", sa.Integer(), nullable=False),
        sa.Column("tag_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["expense_id"], ["expense.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tag_id"], ["tag.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("expense_id", "tag_id"),
    )
    op.create_index(op.f("ix_expense_tag_tag_id"), "expense_tag", ["tag_id"])

    # Ingresos: cuenta y moneda
    op.add_column("income", sa.Column("account_id", sa.Integer(), nullable=True))
    op.add_column(
        "income", sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=3), nullable=True)
    )
    op.add_column(
        "income", sa.Column("exchange_rate", sa.Numeric(precision=18, scale=6), nullable=True)
    )
    op.create_index(op.f("ix_income_account_id"), "income", ["account_id"])
    op.create_foreign_key(
        "fk_income_account_id", "income", "account", ["account_id"], ["id"], ondelete="RESTRICT"
    )


def downgrade() -> None:
    op.drop_constraint("fk_income_account_id", "income", type_="foreignkey")
    op.drop_index(op.f("ix_income_account_id"), table_name="income")
    op.drop_column("income", "exchange_rate")
    op.drop_column("income", "currency")
    op.drop_column("income", "account_id")

    op.drop_index(op.f("ix_expense_tag_tag_id"), table_name="expense_tag")
    op.drop_table("expense_tag")

    op.drop_constraint("fk_expense_installment_plan_id", "expense", type_="foreignkey")
    op.drop_constraint("fk_expense_account_id", "expense", type_="foreignkey")
    op.drop_index(op.f("ix_expense_installment_plan_id"), table_name="expense")
    op.drop_index(op.f("ix_expense_account_id"), table_name="expense")
    op.drop_column("expense", "installment_number")
    op.drop_column("expense", "installment_plan_id")
    op.drop_column("expense", "exchange_rate")
    op.drop_column("expense", "currency")
    op.drop_column("expense", "account_id")

    op.drop_table("installment_plan")
    op.drop_index(op.f("ix_tag_name"), table_name="tag")
    op.drop_table("tag")
    op.drop_index(op.f("ix_budget_category_id"), table_name="budget")
    op.drop_table("budget")
    op.drop_index(op.f("ix_transfer_to_account_id"), table_name="transfer")
    op.drop_index(op.f("ix_transfer_from_account_id"), table_name="transfer")
    op.drop_index(op.f("ix_transfer_date"), table_name="transfer")
    op.drop_table("transfer")
    op.drop_index(op.f("ix_account_name"), table_name="account")
    op.drop_table("account")
