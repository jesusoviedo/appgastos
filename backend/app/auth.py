"""Acceso de un solo usuario: usuario y contraseña del entorno, sesión en una cookie firmada.

La cookie lleva el usuario y su vencimiento firmados con HMAC-SHA256. La clave se deriva de la
contraseña, así que cambiarla cierra todas las sesiones abiertas.
"""

import base64
import hashlib
import hmac
import time

from fastapi import HTTPException, Request, Response, status

from app.config import Settings, get_settings

COOKIE_NAME = "appgastos_session"

# Intentos fallidos de inicio de sesión: como máximo MAX_FAILURES cada WINDOW segundos por origen.
MAX_FAILURES = 5
WINDOW_SECONDS = 300
_failures: dict[str, list[float]] = {}


def _key(settings: Settings) -> bytes:
    return hashlib.sha256(
        f"appgastos|{settings.auth_username}|{settings.auth_password}".encode()
    ).digest()


def _sign(settings: Settings, payload: str) -> str:
    return hmac.new(_key(settings), payload.encode(), hashlib.sha256).hexdigest()


def make_token(settings: Settings, now: float | None = None) -> str:
    expires = int((now or time.time()) + settings.auth_session_days * 86400)
    payload = f"{settings.auth_username}|{expires}"
    encoded = base64.urlsafe_b64encode(payload.encode()).decode()
    return f"{encoded}.{_sign(settings, payload)}"


def verify_token(settings: Settings, token: str | None, now: float | None = None) -> bool:
    if not token or "." not in token:
        return False
    encoded, signature = token.rsplit(".", 1)
    try:
        payload = base64.urlsafe_b64decode(encoded.encode()).decode()
        username, expires = payload.split("|")
        valid_until = int(expires)
    except ValueError:
        return False
    if not hmac.compare_digest(signature, _sign(settings, payload)):
        return False
    return username == settings.auth_username and (now or time.time()) < valid_until


def check_credentials(settings: Settings, username: str, password: str) -> bool:
    # Se comparan ambos campos siempre, para no revelar cuál falló por el tiempo de respuesta.
    user_ok = hmac.compare_digest(username.encode(), settings.auth_username.encode())
    password_ok = hmac.compare_digest(password.encode(), settings.auth_password.encode())
    return user_ok and password_ok


def client_id(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "?")


def _recent(origin: str, now: float) -> list[float]:
    recent = [t for t in _failures.get(origin, []) if now - t < WINDOW_SECONDS]
    _failures[origin] = recent
    return recent


def ensure_not_throttled(origin: str, now: float | None = None) -> None:
    if len(_recent(origin, now or time.time())) >= MAX_FAILURES:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Demasiados intentos fallidos. Esperá unos minutos antes de volver a probar.",
        )


def register_failure(origin: str, now: float | None = None) -> None:
    now = now or time.time()
    _recent(origin, now).append(now)


def clear_failures(origin: str) -> None:
    _failures.pop(origin, None)


def is_authenticated(request: Request) -> bool:
    settings = get_settings()
    if not settings.auth_enabled:
        return True
    return verify_token(settings, request.cookies.get(COOKIE_NAME))


def require_auth(request: Request) -> None:
    """Dependencia de las rutas protegidas."""
    if not is_authenticated(request):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Iniciá sesión para continuar")


def set_session_cookie(request: Request, response: Response, settings: Settings) -> None:
    secure = (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").lower() == "https"
    )
    response.set_cookie(
        COOKIE_NAME,
        make_token(settings),
        max_age=settings.auth_session_days * 86400,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )
