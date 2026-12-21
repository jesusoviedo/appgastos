from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.db import get_session
from app.models import (
    Account,
    AccountCreate,
    AccountRead,
    AccountUpdate,
    Expense,
    Income,
    InstallmentPlan,
    Transfer,
    TransferCreate,
    TransferRead,
    TransferUpdate,
)
from app.routers.common import OptionalMonthQuery, parse_month
from app.services.accounts import account_balances, account_usage

router = APIRouter(prefix="/api/accounts", tags=["Cuentas"])
transfers_router = APIRouter(prefix="/api/transfers", tags=["Transferencias"])


def _get_or_404(session: Session, account_id: int) -> Account:
    account = session.get(Account, account_id)
    if account is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cuenta no encontrada")
    return account


def _commit(session: Session) -> None:
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ya existe una cuenta con ese nombre"
        ) from exc


def _read(account: Account, balances: dict[int, object], usage: dict[int, int]) -> AccountRead:
    return AccountRead.model_validate(
        account,
        update={"balance": balances.get(account.id, 0), "usage_count": usage.get(account.id, 0)},
    )


@router.get("", response_model=list[AccountRead])
def list_accounts(session: Session = Depends(get_session)) -> list[AccountRead]:
    """Cuentas con su saldo actual (en moneda principal) y cuántos movimientos las usan."""
    balances = account_balances(session)
    usage = account_usage(session)
    accounts = session.exec(select(Account).order_by(Account.name))
    return [_read(a, balances, usage) for a in accounts]


@router.post("", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
def create_account(data: AccountCreate, session: Session = Depends(get_session)) -> AccountRead:
    account = Account.model_validate(data)
    session.add(account)
    _commit(session)
    session.refresh(account)
    return _read(account, account_balances(session), {})


@router.patch("/{account_id}", response_model=AccountRead)
def update_account(
    account_id: int, data: AccountUpdate, session: Session = Depends(get_session)
) -> AccountRead:
    account = _get_or_404(session, account_id)
    account.sqlmodel_update(data.model_dump(exclude_unset=True))
    session.add(account)
    _commit(session)
    session.refresh(account)
    return _read(account, account_balances(session), account_usage(session))


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    account_id: int,
    reassign_to: int | None = None,
    clear: bool = False,
    session: Session = Depends(get_session),
) -> None:
    """Elimina la cuenta. Con movimientos, `reassign_to` los pasa a otra cuenta y `clear=true`
    los deja sin cuenta. Las transferencias hay que eliminarlas antes."""
    _get_or_404(session, account_id)
    transfers = session.exec(
        select(func.count())
        .select_from(Transfer)
        .where((Transfer.from_account_id == account_id) | (Transfer.to_account_id == account_id))
    ).one()
    if transfers:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"La cuenta tiene {transfers} transferencia(s). Eliminalas primero.",
        )
    models = (Expense, Income, InstallmentPlan)
    in_use = sum(
        session.exec(
            select(func.count()).select_from(model).where(model.account_id == account_id)
        ).one()
        for model in models
    )
    if in_use:
        if reassign_to is None and not clear:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"La cuenta tiene {in_use} movimiento(s). Elegí otra cuenta o dejalos sin cuenta.",
            )
        if reassign_to is not None and (
            clear or reassign_to == account_id or session.get(Account, reassign_to) is None
        ):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "La cuenta de destino no es válida"
            )
        for model in models:
            session.exec(
                update(model).where(model.account_id == account_id).values(account_id=reassign_to)
            )
    session.delete(session.get(Account, account_id))
    session.commit()


# --- Transferencias ---------------------------------------------------------------------------
def _check_accounts(session: Session, *ids: int) -> None:
    for account_id in ids:
        if session.get(Account, account_id) is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La cuenta no existe")


@transfers_router.get("", response_model=list[TransferRead])
def list_transfers(
    month: OptionalMonthQuery = None, session: Session = Depends(get_session)
) -> list[Transfer]:
    query = select(Transfer)
    if month:
        period = parse_month(month)
        query = query.where(Transfer.date >= period.start, Transfer.date < period.end)
    return list(session.exec(query.order_by(col(Transfer.date).desc(), col(Transfer.id).desc())))


@transfers_router.post("", response_model=TransferRead, status_code=status.HTTP_201_CREATED)
def create_transfer(data: TransferCreate, session: Session = Depends(get_session)) -> Transfer:
    _check_accounts(session, data.from_account_id, data.to_account_id)
    transfer = Transfer.model_validate(data)
    session.add(transfer)
    session.commit()
    session.refresh(transfer)
    return transfer


@transfers_router.patch("/{transfer_id}", response_model=TransferRead)
def update_transfer(
    transfer_id: int, data: TransferUpdate, session: Session = Depends(get_session)
) -> Transfer:
    transfer = session.get(Transfer, transfer_id)
    if transfer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transferencia no encontrada")
    changes = data.model_dump(exclude_unset=True)
    origin = changes.get("from_account_id", transfer.from_account_id)
    destination = changes.get("to_account_id", transfer.to_account_id)
    if origin == destination:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "La cuenta de origen y la de destino deben ser distintas",
        )
    _check_accounts(session, origin, destination)
    transfer.sqlmodel_update(changes)
    session.add(transfer)
    session.commit()
    session.refresh(transfer)
    return transfer


@transfers_router.delete("/{transfer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transfer(transfer_id: int, session: Session = Depends(get_session)) -> None:
    transfer = session.get(Transfer, transfer_id)
    if transfer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transferencia no encontrada")
    session.delete(transfer)
    session.commit()
