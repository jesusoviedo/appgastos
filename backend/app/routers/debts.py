from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, col, select

from app.config import get_settings
from app.db import get_session
from app.models import (
    Debt,
    DebtCreate,
    DebtPayment,
    DebtPaymentCreate,
    DebtPaymentRead,
    DebtRead,
    DebtUpdate,
)
from app.services.debts import debt_progress, list_debts, paid_by_debt

router = APIRouter(prefix="/api/debts", tags=["Deudas"])


def _get_or_404(session: Session, debt_id: int) -> Debt:
    debt = session.get(Debt, debt_id)
    if debt is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deuda no encontrada")
    return debt


def _paid(session: Session, debt_id: int) -> Decimal:
    return paid_by_debt(session).get(debt_id, Decimal(0))


def _read(session: Session, debt: Debt) -> DebtRead:
    return debt_progress(debt, _paid(session, debt.id), get_settings().today())


@router.get("", response_model=list[DebtRead])
def get_debts(session: Session = Depends(get_session)) -> list[DebtRead]:
    """Deudas y préstamos con lo pagado, lo pendiente y si están vencidos."""
    return list_debts(session, get_settings().today())


@router.post("", response_model=DebtRead, status_code=status.HTTP_201_CREATED)
def create_debt(data: DebtCreate, session: Session = Depends(get_session)) -> DebtRead:
    if data.due_date is not None and data.due_date < data.date:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "El vencimiento es anterior a la fecha"
        )
    debt = Debt.model_validate(data)
    session.add(debt)
    session.commit()
    session.refresh(debt)
    return _read(session, debt)


@router.patch("/{debt_id}", response_model=DebtRead)
def update_debt(
    debt_id: int, data: DebtUpdate, session: Session = Depends(get_session)
) -> DebtRead:
    debt = _get_or_404(session, debt_id)
    changes = data.model_dump(exclude_unset=True)
    debt.sqlmodel_update(changes)
    if debt.due_date is not None and debt.due_date < debt.date:
        session.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "El vencimiento es anterior a la fecha"
        )
    if debt.amount < _paid(session, debt_id):
        session.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "El monto no puede ser menor a lo ya pagado"
        )
    session.add(debt)
    session.commit()
    session.refresh(debt)
    return _read(session, debt)


@router.delete("/{debt_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_debt(debt_id: int, session: Session = Depends(get_session)) -> None:
    """Borra la deuda y todos sus pagos."""
    session.delete(_get_or_404(session, debt_id))
    session.commit()


@router.get("/{debt_id}/payments", response_model=list[DebtPaymentRead])
def list_payments(debt_id: int, session: Session = Depends(get_session)) -> list[DebtPayment]:
    _get_or_404(session, debt_id)
    query = (
        select(DebtPayment)
        .where(DebtPayment.debt_id == debt_id)
        .order_by(col(DebtPayment.date).desc(), col(DebtPayment.id).desc())
    )
    return list(session.exec(query))


@router.post(
    "/{debt_id}/payments", response_model=DebtPaymentRead, status_code=status.HTTP_201_CREATED
)
def add_payment(
    debt_id: int, data: DebtPaymentCreate, session: Session = Depends(get_session)
) -> DebtPayment:
    debt = _get_or_404(session, debt_id)
    pending = debt.amount - _paid(session, debt_id)
    if data.amount > pending:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "El pago supera lo que queda pendiente"
        )
    payment = DebtPayment.model_validate(data, update={"debt_id": debt_id})
    session.add(payment)
    session.commit()
    session.refresh(payment)
    return payment


@router.delete("/{debt_id}/payments/{payment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_payment(debt_id: int, payment_id: int, session: Session = Depends(get_session)) -> None:
    payment = session.get(DebtPayment, payment_id)
    if payment is None or payment.debt_id != debt_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pago no encontrado")
    session.delete(payment)
    session.commit()
