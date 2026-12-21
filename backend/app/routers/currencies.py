from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel import Session, col, select

from app.config import get_settings
from app.db import get_session
from app.models import Expense, Income

router = APIRouter(prefix="/api/currencies", tags=["Monedas"])


class CurrencyInfo(BaseModel):
    code: str
    last_rate: float | None = None


@router.get("", response_model=list[CurrencyInfo])
def list_currencies(session: Session = Depends(get_session)) -> list[CurrencyInfo]:
    """Monedas extra y la última cotización usada en cada una (para proponerla en el formulario)."""
    result = []
    for code in get_settings().extra_currency_list:
        latest = None
        for model in (Expense, Income):
            row = session.exec(
                select(model.date, model.id, model.exchange_rate)
                .where(model.currency == code)
                .order_by(col(model.date).desc(), col(model.id).desc())
                .limit(1)
            ).first()
            if row and (latest is None or (row[0], row[1]) > (latest[0], latest[1])):
                latest = row
        result.append(CurrencyInfo(code=code, last_rate=float(latest[2]) if latest else None))
    return result
