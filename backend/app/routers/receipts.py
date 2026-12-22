from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlmodel import Session

from app.config import get_settings
from app.db import get_session
from app.models import ReceiptScan
from app.services import ocr
from app.services.receipts import scan_receipt

router = APIRouter(prefix="/api/receipts", tags=["Tickets"])

MAX_BYTES = 8 * 1024 * 1024


@router.post("/scan", response_model=ReceiptScan)
def scan(
    file: Annotated[UploadFile, File(description="Foto del ticket (JPG o PNG)")],
    session: Session = Depends(get_session),
) -> ReceiptScan:
    """Lee un ticket y propone monto, fecha, comercio y categoría. No guarda nada."""
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Subí una imagen (JPG o PNG)")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "La foto pesa más de 8 MB")
    if not ocr.is_available():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "La lectura de tickets no está instalada en este servidor",
        )
    try:
        return scan_receipt(session, get_settings(), data)
    except ocr.OcrError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
