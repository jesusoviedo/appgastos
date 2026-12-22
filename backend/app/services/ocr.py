"""Lectura de texto de una foto con Tesseract (corre local: la imagen no sale de tu servidor)."""

import io
import shutil
import subprocess

from PIL import Image, ImageOps, UnidentifiedImageError

LANGUAGES = "spa+eng"
MAX_SIDE = 2400
MIN_SIDE = 1200
TIMEOUT_SECONDS = 40


class OcrError(Exception):
    """No se pudo leer la imagen (el mensaje es apto para mostrarle al usuario)."""


class OcrUnavailable(OcrError):
    """Tesseract no está instalado en este servidor."""


def is_available() -> bool:
    return shutil.which("tesseract") is not None


def prepare(image_bytes: bytes) -> bytes:
    """Orienta según EXIF, pasa a grises, ajusta el contraste y escala a un tamaño legible."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as source:
            image = ImageOps.exif_transpose(source).convert("L")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise OcrError("No pude abrir el archivo: mandá una foto (JPG o PNG).") from exc
    image = ImageOps.autocontrast(image, cutoff=1)
    longest = max(image.size)
    scale = (
        MAX_SIDE / longest
        if longest > MAX_SIDE
        else MIN_SIDE / longest
        if longest < MIN_SIDE
        else 1
    )
    if scale != 1:
        image = image.resize((round(image.width * scale), round(image.height * scale)))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def read_text(image_bytes: bytes) -> str:
    """Texto del ticket, línea por línea."""
    if not is_available():
        raise OcrUnavailable("La lectura de tickets no está instalada en este servidor.")
    png = prepare(image_bytes)
    try:
        # psm 6: un bloque uniforme de texto, lo habitual en un ticket.
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", LANGUAGES, "--psm", "6"],
            input=png,
            capture_output=True,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise OcrError("La lectura tardó demasiado: probá con una foto más chica.") from exc
    if result.returncode != 0:
        raise OcrError("No pude leer el ticket. Probá con una foto más nítida.")
    return result.stdout.decode("utf-8", errors="replace")
