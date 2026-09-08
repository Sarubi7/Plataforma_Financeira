"""Fixtures de teste. Usa SQLite em memória (StaticPool)."""

from __future__ import annotations

import os

os.environ.setdefault("PIF_DATABASE_URL", "sqlite://")
os.environ.setdefault("PIF_ENV", "test")
# Retry rápido nos testes (sem esperas reais de backoff).
os.environ.setdefault("PIF_HTTP_MAX_RETRIES", "2")
os.environ.setdefault("PIF_HTTP_RETRY_BACKOFF_SECONDS", "0")

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.services.data_sources import ensure_data_sources  # noqa: E402


@pytest.fixture(autouse=True)
def _schema() -> Iterator[None]:
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as session:
        ensure_data_sources(session)
        yield session


@pytest.fixture
def client() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as c:
        yield c
