"""Fixtures de prueba.

Por defecto usa SQLite en memoria para correr sin servicios externos. Para probar contra
PostgreSQL, definí TEST_DATABASE_URL (la base se vacía en cada test).
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.main import app
from app.seed import ensure_default_categories, ensure_default_income_categories

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite://")


@pytest.fixture
def engine():
    if TEST_DATABASE_URL.startswith("sqlite"):
        engine = create_engine(
            TEST_DATABASE_URL,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    else:
        engine = create_engine(TEST_DATABASE_URL)
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield engine
    SQLModel.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def session(engine) -> Iterator[Session]:
    with Session(engine) as session:
        ensure_default_categories(session)
        ensure_default_income_categories(session)
        yield session


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def category_id(client: TestClient) -> int:
    return client.get("/api/categories").json()[0]["id"]


@pytest.fixture
def income_category_id(client: TestClient) -> int:
    return client.get("/api/income-categories").json()[0]["id"]
