from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel

from app import auth
from app.config import get_settings

router = APIRouter(prefix="/api/auth", tags=["Acceso"])


class LoginData(BaseModel):
    username: str
    password: str


class SessionInfo(BaseModel):
    auth_required: bool
    authenticated: bool
    username: str | None = None


def _info(request: Request) -> SessionInfo:
    settings = get_settings()
    authenticated = auth.is_authenticated(request)
    return SessionInfo(
        auth_required=settings.auth_enabled,
        authenticated=authenticated,
        username=settings.auth_username if authenticated and settings.auth_enabled else None,
    )


@router.get("/me", response_model=SessionInfo)
def me(request: Request) -> SessionInfo:
    """Si hace falta iniciar sesión y si la sesión actual es válida."""
    return _info(request)


@router.post("/login", response_model=SessionInfo)
def login(data: LoginData, request: Request, response: Response) -> SessionInfo:
    settings = get_settings()
    if not settings.auth_enabled:
        return _info(request)
    origin = auth.client_id(request)
    auth.ensure_not_throttled(origin)
    if not auth.check_credentials(settings, data.username.strip(), data.password):
        auth.register_failure(origin)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos")
    auth.clear_failures(origin)
    auth.set_session_cookie(request, response, settings)
    return SessionInfo(auth_required=True, authenticated=True, username=settings.auth_username)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(auth.COOKIE_NAME, path="/")
