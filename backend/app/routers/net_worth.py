from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.config import get_settings
from app.db import get_session
from app.services.net_worth import net_worth_report

router = APIRouter(prefix="/api/net-worth", tags=["Patrimonio"])


@router.get("")
def get_net_worth(
    months: Annotated[int, Query(ge=1, le=120)] = 24,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Patrimonio de hoy, su composición, su evolución mensual y una proyección a 6 meses."""
    return net_worth_report(session, get_settings().today(), months)
