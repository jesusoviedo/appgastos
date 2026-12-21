from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel import Session

from app.config import get_settings
from app.db import get_session
from app.services.money import last_exchange_rate

router = APIRouter(prefix="/api/currencies", tags=["Monedas"])


class CurrencyInfo(BaseModel):
    code: str
    last_rate: float | None = None


@router.get("", response_model=list[CurrencyInfo])
def list_currencies(session: Session = Depends(get_session)) -> list[CurrencyInfo]:
    """Monedas extra y la última cotización usada en cada una (para proponerla en el formulario)."""
    return [
        CurrencyInfo(
            code=code,
            last_rate=float(rate) if (rate := last_exchange_rate(session, code)) else None,
        )
        for code in get_settings().extra_currency_list
    ]
