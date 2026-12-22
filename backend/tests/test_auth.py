"""Acceso de un solo usuario con contraseña."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app import auth
from app.config import get_settings


@pytest.fixture
def protected(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("AUTH_USERNAME", "jesus")
    monkeypatch.setenv("AUTH_PASSWORD", "clave-larga-123")
    get_settings.cache_clear()
    auth._failures.clear()
    yield client
    monkeypatch.undo()
    get_settings.cache_clear()
    auth._failures.clear()


def _login(client: TestClient, username="jesus", password="clave-larga-123"):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_open_when_no_password_is_configured(client: TestClient) -> None:
    assert client.get("/api/categories").status_code == 200
    info = client.get("/api/auth/me").json()
    assert info == {"auth_required": False, "authenticated": True, "username": None}


def test_api_requires_login(protected: TestClient) -> None:
    assert protected.get("/api/categories").status_code == 401
    assert protected.get("/api/reports/monthly", params={"month": "2026-05"}).status_code == 401
    assert protected.post("/api/expenses", json={}).status_code == 401
    assert protected.delete("/api/expenses/1").status_code == 401
    assert protected.get("/api/transfers").status_code == 401
    assert protected.get("/api/alerts").status_code == 401
    # Lo público: salud, configuración y el estado de la sesión.
    assert protected.get("/api/health").status_code == 200
    assert protected.get("/api/config").status_code == 200
    info = protected.get("/api/auth/me").json()
    assert info == {"auth_required": True, "authenticated": False, "username": None}


def test_login_sets_http_only_cookie_and_opens_the_api(protected: TestClient) -> None:
    response = _login(protected)
    assert response.status_code == 200
    assert response.json()["authenticated"] is True
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert "Secure" not in cookie
    assert protected.get("/api/categories").status_code == 200
    assert protected.get("/api/auth/me").json()["username"] == "jesus"


def test_cookie_is_secure_behind_https_proxy(protected: TestClient) -> None:
    response = protected.post(
        "/api/auth/login",
        json={"username": "jesus", "password": "clave-larga-123"},
        headers={"X-Forwarded-Proto": "https"},
    )
    assert "Secure" in response.headers["set-cookie"]


def test_wrong_credentials_are_rejected(protected: TestClient) -> None:
    assert _login(protected, password="otra").status_code == 401
    assert _login(protected, username="otro").status_code == 401
    assert protected.get("/api/categories").status_code == 401


def test_logout_closes_the_session(protected: TestClient) -> None:
    _login(protected)
    assert protected.post("/api/auth/logout").status_code == 204
    assert protected.get("/api/categories").status_code == 401


def test_repeated_failures_are_throttled(protected: TestClient) -> None:
    for _ in range(auth.MAX_FAILURES):
        assert _login(protected, password="mal").status_code == 401
    blocked = _login(protected)  # ni siquiera la contraseña correcta pasa mientras dura el bloqueo
    assert blocked.status_code == 429


def test_success_resets_failure_count(protected: TestClient) -> None:
    for _ in range(auth.MAX_FAILURES - 1):
        _login(protected, password="mal")
    assert _login(protected).status_code == 200
    for _ in range(auth.MAX_FAILURES - 1):
        assert _login(protected, password="mal").status_code == 401


def test_token_expiry_and_tampering() -> None:
    settings = get_settings().model_copy(
        update={"auth_username": "u", "auth_password": "p", "auth_session_days": 1}
    )
    token = auth.make_token(settings, now=1_000)
    assert auth.verify_token(settings, token, now=1_000 + 3600)
    assert not auth.verify_token(settings, token, now=1_000 + 86_400 + 1)
    assert not auth.verify_token(settings, token + "0", now=1_000)
    assert not auth.verify_token(settings, "basura", now=1_000)
    assert not auth.verify_token(settings, None)
    other = settings.model_copy(update={"auth_password": "q"})
    assert not auth.verify_token(other, token, now=1_000)  # cambiar la clave cierra sesiones


def test_docs_follow_the_same_access_as_the_api(protected: TestClient) -> None:
    assert protected.get("/docs").status_code == 401
    assert protected.get("/openapi.json").status_code == 401
    _login(protected)
    assert protected.get("/docs").status_code == 200
    schema = protected.get("/openapi.json")
    assert schema.status_code == 200
    assert "/api/expenses" in schema.json()["paths"]


def test_docs_are_open_without_password(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
