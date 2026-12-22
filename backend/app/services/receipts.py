"""Del archivo de una foto de ticket a un gasto propuesto."""

from sqlalchemy import func
from sqlmodel import Session, col, select

from app.config import Settings
from app.models import Category, Expense, ReceiptFound, ReceiptScan
from app.services import ocr
from app.services.receipt_parser import parse_receipt


def _last_category(session: Session, merchant: str) -> int | None:
    """Categoría del último gasto cargado con el mismo comercio, si todavía existe."""
    if not merchant:
        return None
    category_id = session.exec(
        select(Expense.category_id)
        .where(func.lower(Expense.description) == merchant.lower())
        .order_by(col(Expense.date).desc(), col(Expense.id).desc())
        .limit(1)
    ).first()
    return category_id if category_id and session.get(Category, category_id) else None


def scan_receipt(session: Session, settings: Settings, image: bytes) -> ReceiptScan:
    text = ocr.read_text(image)
    if not text.strip():
        raise ocr.OcrError("No encontré texto en la foto. Probá con una más nítida y de frente.")
    today = settings.today()
    guess = parse_receipt(text, today)
    return ReceiptScan(
        amount=guess.amount,
        date=guess.date or today,
        description=guess.merchant,
        category_id=_last_category(session, guess.merchant),
        found=ReceiptFound(
            amount=guess.amount is not None,
            date=guess.date is not None,
            merchant=bool(guess.merchant),
        ),
        text=text[:2000],
    )
