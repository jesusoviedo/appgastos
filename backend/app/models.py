"""Modelos de base de datos y esquemas de la API."""

import datetime as dt
import re
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import PlainSerializer, field_validator, model_validator
from sqlalchemy import BigInteger, Column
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


class CategoryWithUsage(CategoryRead):
    """Categoría con la cantidad de movimientos que la usan."""

    usage_count: int = 0


class IncomeCategory(CategoryBase, table=True):
    """Categorías de ingresos (salario, freelance…), separadas de las de gastos."""

    __tablename__ = "income_category"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=60, unique=True, index=True)
    created_at: dt.datetime = Field(default_factory=utcnow)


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
    account_id: int | None = Field(
        default=None, foreign_key="account.id", index=True, ondelete="RESTRICT"
    )
    currency: str | None = Field(
        default=None, max_length=3, description="Moneda del monto; vacío = moneda principal"
    )
    exchange_rate: Decimal | None = Field(
        default=None,
        max_digits=18,
        decimal_places=6,
        description="Cuánto vale 1 unidad de `currency` en la moneda principal",
    )


class ExpenseTag(SQLModel, table=True):
    __tablename__ = "expense_tag"

    expense_id: int = Field(foreign_key="expense.id", primary_key=True, ondelete="CASCADE")
    tag_id: int = Field(foreign_key="tag.id", primary_key=True, ondelete="CASCADE", index=True)


class Tag(SQLModel, table=True):
    """Etiqueta libre para agrupar gastos de distintas categorías (un viaje, un evento…)."""

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=40, unique=True, index=True)
    created_at: dt.datetime = Field(default_factory=utcnow)

    expenses: list["Expense"] = Relationship(back_populates="tags", link_model=ExpenseTag)


class TagRead(SQLModel):
    id: int
    name: str


class Expense(ExpenseBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    installment_plan_id: int | None = Field(
        default=None, foreign_key="installment_plan.id", index=True, ondelete="CASCADE"
    )
    installment_number: int | None = None
    client_id: str | None = Field(
        default=None,
        max_length=64,
        index=True,
        unique=True,
        description="Clave de idempotencia (cabecera Idempotency-Key): evita duplicar un reenvío",
    )
    created_at: dt.datetime = Field(default_factory=utcnow)

    category: Category | None = Relationship(back_populates="expenses")
    tags: list[Tag] = Relationship(back_populates="expenses", link_model=ExpenseTag)


class ExpenseCreate(ExpenseBase):
    tags: list[str] = []


class ExpenseUpdate(SQLModel):
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    date: dt.date | None = None
    description: str | None = Field(default=None, min_length=1, max_length=255)
    category_id: int | None = None
    is_recurring: bool | None = None
    account_id: int | None = None
    currency: str | None = Field(default=None, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=6)
    tags: list[str] | None = None


class ExpenseRead(ExpenseBase):
    id: int
    amount: Money
    exchange_rate: Money | None = None
    installment_plan_id: int | None = None
    installment_number: int | None = None
    tags: list[TagRead] = []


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
    category_id: int | None = Field(
        default=None, foreign_key="income_category.id", index=True, ondelete="RESTRICT"
    )
    account_id: int | None = Field(
        default=None, foreign_key="account.id", index=True, ondelete="RESTRICT"
    )
    currency: str | None = Field(default=None, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, max_digits=18, decimal_places=6)


class Income(IncomeBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    client_id: str | None = Field(
        default=None,
        max_length=64,
        index=True,
        unique=True,
        description="Clave de idempotencia (cabecera Idempotency-Key): evita duplicar un reenvío",
    )
    created_at: dt.datetime = Field(default_factory=utcnow)


class IncomeCreate(IncomeBase):
    pass


class IncomeUpdate(SQLModel):
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    date: dt.date | None = None
    description: str | None = Field(default=None, min_length=1, max_length=255)
    is_recurring: bool | None = None
    category_id: int | None = None
    account_id: int | None = None
    currency: str | None = Field(default=None, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=6)


class IncomeRead(IncomeBase):
    id: int
    amount: Money
    exchange_rate: Money | None = None


# ---------------------------------------------------------------------------
# Copia de movimientos frecuentes y sugerencias
# ---------------------------------------------------------------------------
class RecurringCandidate(SQLModel):
    """Movimiento frecuente del mes anterior que se copiaría al mes indicado."""

    source_id: int
    description: str
    category_id: int | None = None
    amount: Money
    currency: str | None = None
    date: dt.date


class CopyItem(SQLModel):
    source_id: int
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class CopyRecurringRequest(SQLModel):
    """Qué copiar y con qué monto. Sin cuerpo se copian todos tal como estaban."""

    items: list[CopyItem]


class Suggestion(SQLModel):
    description: str
    category_id: int | None = None
    amount: Money
    is_recurring: bool
    uses: int


# ---------------------------------------------------------------------------
# Presupuestos
# ---------------------------------------------------------------------------
class Budget(SQLModel, table=True):
    """Límite de gasto mensual de una categoría (en la moneda principal)."""

    id: int | None = Field(default=None, primary_key=True)
    category_id: int = Field(foreign_key="category.id", unique=True, index=True, ondelete="CASCADE")
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    created_at: dt.datetime = Field(default_factory=utcnow)


class BudgetInput(SQLModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class BudgetRead(SQLModel):
    id: int
    category_id: int
    amount: Money


# ---------------------------------------------------------------------------
# Cuentas y transferencias
# ---------------------------------------------------------------------------
ACCOUNT_KINDS = ("cash", "bank", "card", "other")


class AccountBase(SQLModel):
    name: str = Field(min_length=1, max_length=60)
    kind: str = Field(default="bank", max_length=10, description="cash, bank, card u other")
    color: str = Field(default="#5470c6", max_length=7)
    initial_balance: Decimal = Field(default=Decimal(0), max_digits=14, decimal_places=2)

    _name = field_validator("name")(_check_name)
    _color = field_validator("color")(_check_color)

    @field_validator("kind")
    @classmethod
    def _check_kind(cls, value: str) -> str:
        if value not in ACCOUNT_KINDS:
            raise ValueError(f"El tipo de cuenta debe ser uno de: {', '.join(ACCOUNT_KINDS)}")
        return value


class Account(AccountBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=60, unique=True, index=True)
    created_at: dt.datetime = Field(default_factory=utcnow)


class AccountCreate(AccountBase):
    pass


class AccountUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    kind: str | None = Field(default=None, max_length=10)
    color: str | None = Field(default=None, max_length=7)
    initial_balance: Decimal | None = Field(default=None, max_digits=14, decimal_places=2)

    _name = field_validator("name")(_check_name)
    _color = field_validator("color")(_check_color)

    @field_validator("kind")
    @classmethod
    def _check_kind(cls, value: str | None) -> str | None:
        if value is not None and value not in ACCOUNT_KINDS:
            raise ValueError(f"El tipo de cuenta debe ser uno de: {', '.join(ACCOUNT_KINDS)}")
        return value


class AccountRead(AccountBase):
    id: int
    initial_balance: Money
    balance: Money = Decimal(0)
    usage_count: int = 0


class TransferBase(SQLModel):
    date: dt.date = Field(index=True)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    from_account_id: int = Field(foreign_key="account.id", index=True, ondelete="RESTRICT")
    to_account_id: int = Field(foreign_key="account.id", index=True, ondelete="RESTRICT")
    description: str = Field(default="", max_length=255)


class Transfer(TransferBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: dt.datetime = Field(default_factory=utcnow)


class TransferCreate(TransferBase):
    @model_validator(mode="after")
    def _different_accounts(self) -> "TransferCreate":
        if self.from_account_id == self.to_account_id:
            raise ValueError("La cuenta de origen y la de destino deben ser distintas")
        return self


class TransferUpdate(SQLModel):
    date: dt.date | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    from_account_id: int | None = None
    to_account_id: int | None = None
    description: str | None = Field(default=None, max_length=255)


class TransferRead(TransferBase):
    id: int
    amount: Money


# ---------------------------------------------------------------------------
# Compras en cuotas
# ---------------------------------------------------------------------------
class InstallmentPlan(SQLModel, table=True):
    """Una compra pagada en cuotas. Cada cuota es un gasto común enlazado a este plan."""

    __tablename__ = "installment_plan"

    id: int | None = Field(default=None, primary_key=True)
    description: str = Field(max_length=255)
    total_amount: Decimal = Field(max_digits=14, decimal_places=2)
    count: int
    start_date: dt.date
    category_id: int = Field(foreign_key="category.id", ondelete="RESTRICT")
    account_id: int | None = Field(default=None, foreign_key="account.id", ondelete="RESTRICT")
    currency: str | None = Field(default=None, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, max_digits=18, decimal_places=6)
    created_at: dt.datetime = Field(default_factory=utcnow)


class InstallmentPlanCreate(SQLModel):
    description: str = Field(min_length=1, max_length=255)
    total_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    count: int = Field(ge=2, le=60)
    start_date: dt.date
    category_id: int
    account_id: int | None = None
    currency: str | None = Field(default=None, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=6)
    tags: list[str] = []


class InstallmentPlanRead(SQLModel):
    id: int
    description: str
    total_amount: Money
    count: int
    start_date: dt.date
    category_id: int
    account_id: int | None = None
    currency: str | None = None
    exchange_rate: Money | None = None
    paid: int = 0
    next_date: dt.date | None = None
    remaining_amount: Money = Decimal(0)
    installments: list[ExpenseRead] = []


# ---------------------------------------------------------------------------
# Importación de extractos
# ---------------------------------------------------------------------------
class ImportRow(SQLModel):
    kind: Literal["expense", "income"]
    date: dt.date
    description: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class ImportPreviewRequest(SQLModel):
    rows: list[ImportRow] = Field(max_length=5000)


class ImportPreviewRow(SQLModel):
    duplicate: str | None = None  # "exact", "similar" o None
    category_id: int | None = None


class ImportCommitRow(ImportRow):
    category_id: int | None = None


class ImportCommitRequest(SQLModel):
    rows: list[ImportCommitRow] = Field(max_length=5000)
    account_id: int | None = None


class ImportResult(SQLModel):
    expenses: int
    incomes: int


# ---------------------------------------------------------------------------
# Metas de ahorro
# ---------------------------------------------------------------------------
class GoalBase(SQLModel):
    name: str = Field(min_length=1, max_length=80)
    target_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    target_date: dt.date | None = Field(default=None, description="Fecha en que querés llegar")
    color: str = Field(default="#3ba272", max_length=7)

    _name = field_validator("name")(_check_name)
    _color = field_validator("color")(_check_color)


class SavingsGoal(GoalBase, table=True):
    __tablename__ = "savings_goal"

    id: int | None = Field(default=None, primary_key=True)
    created_at: dt.datetime = Field(default_factory=utcnow)


class GoalCreate(GoalBase):
    pass


class GoalUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    target_amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    target_date: dt.date | None = None
    color: str | None = Field(default=None, max_length=7)

    _name = field_validator("name")(_check_name)
    _color = field_validator("color")(_check_color)


class GoalContributionBase(SQLModel):
    date: dt.date
    amount: Decimal = Field(max_digits=14, decimal_places=2, description="Negativo = retiro")
    note: str = Field(default="", max_length=255)

    @field_validator("amount")
    @classmethod
    def _not_zero(cls, value: Decimal) -> Decimal:
        if value == 0:
            raise ValueError("El monto no puede ser cero")
        return value


class GoalContribution(GoalContributionBase, table=True):
    __tablename__ = "goal_contribution"

    id: int | None = Field(default=None, primary_key=True)
    goal_id: int = Field(foreign_key="savings_goal.id", index=True, ondelete="CASCADE")
    date: dt.date = Field(index=True)
    created_at: dt.datetime = Field(default_factory=utcnow)


class GoalContributionCreate(GoalContributionBase):
    pass


class GoalContributionRead(GoalContributionBase):
    id: int
    amount: Money


class GoalRead(GoalBase):
    id: int
    target_amount: Money
    saved: Money
    remaining: Money
    percent: float
    status: Literal["open", "done", "late"]
    months_left: int | None = None
    monthly_needed: Money | None = None


# ---------------------------------------------------------------------------
# Deudas y préstamos
# ---------------------------------------------------------------------------
DEBT_KINDS = ("owe", "owed")  # owe = yo debo, owed = me deben


class DebtBase(SQLModel):
    kind: str = Field(max_length=4, description="owe (yo debo) u owed (me deben)")
    person: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=255)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    date: dt.date = Field(description="Cuándo se originó la deuda")
    due_date: dt.date | None = Field(default=None, description="Fecha límite para saldarla")

    _person = field_validator("person")(_check_name)

    @field_validator("kind")
    @classmethod
    def _check_kind(cls, value: str) -> str:
        if value not in DEBT_KINDS:
            raise ValueError("El tipo debe ser «owe» (yo debo) u «owed» (me deben)")
        return value


class Debt(DebtBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: dt.datetime = Field(default_factory=utcnow)


class DebtCreate(DebtBase):
    pass


class DebtUpdate(SQLModel):
    person: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=255)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    date: dt.date | None = None
    due_date: dt.date | None = None

    _person = field_validator("person")(_check_name)


class DebtPaymentBase(SQLModel):
    date: dt.date
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    note: str = Field(default="", max_length=255)


class DebtPayment(DebtPaymentBase, table=True):
    __tablename__ = "debt_payment"

    id: int | None = Field(default=None, primary_key=True)
    debt_id: int = Field(foreign_key="debt.id", index=True, ondelete="CASCADE")
    date: dt.date = Field(index=True)
    created_at: dt.datetime = Field(default_factory=utcnow)


class DebtPaymentCreate(DebtPaymentBase):
    pass


class DebtPaymentRead(DebtPaymentBase):
    id: int
    amount: Money


class DebtRead(DebtBase):
    id: int
    amount: Money
    paid: Money
    pending: Money
    status: Literal["open", "paid", "overdue"]
    days_to_due: int | None = None


# ---------------------------------------------------------------------------
# Tareas automáticas (para no repetirlas en el mismo mes)
# ---------------------------------------------------------------------------
class JobRun(SQLModel, table=True):
    __tablename__ = "job_run"

    key: str = Field(primary_key=True, max_length=60)
    ran_at: dt.datetime = Field(default_factory=utcnow)


# ---------------------------------------------------------------------------
# Lectura de tickets
# ---------------------------------------------------------------------------
class ReceiptFound(SQLModel):
    amount: bool
    date: bool
    merchant: bool


class ReceiptScan(SQLModel):
    """Lo que se pudo leer de la foto de un ticket; siempre se confirma antes de guardar."""

    amount: Money | None = None
    date: dt.date
    description: str = ""
    category_id: int | None = None
    found: ReceiptFound
    text: str = ""


# ---------------------------------------------------------------------------
# Avisos del bot de Telegram
# ---------------------------------------------------------------------------
class NotificationPref(SQLModel, table=True):
    """Qué avisos recibe cada chat. Sin fila, recibe todos."""

    __tablename__ = "notification_pref"

    chat_id: int = Field(sa_column=Column(BigInteger, primary_key=True, autoincrement=False))
    alerts: bool = True
    weekly: bool = True
    reminder: bool = True
    updated_at: dt.datetime = Field(default_factory=utcnow)
