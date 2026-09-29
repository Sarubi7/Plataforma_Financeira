"""Configuração do banco: engine, sessão e Base declarativa.

MVP usa SQLite; produção usa PostgreSQL. Todo acesso é via SQLAlchemy — nenhum
SQL específico de fornecedor. Ver docs/adr/0001-sqlite-no-mvp.md.
"""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings

_connect_args: dict = {}
_engine_kwargs: dict = {"pool_pre_ping": True, "future": True}
_is_sqlite = settings.database_url.startswith("sqlite")
_is_memory = _is_sqlite and (
    ":memory:" in settings.database_url or settings.database_url in ("sqlite://", "sqlite:///")
)
if _is_sqlite:
    _connect_args = {"check_same_thread": False}
if _is_memory:
    # Uma única conexão compartilhada mantém o banco em memória vivo entre threads.
    _engine_kwargs["poolclass"] = StaticPool
    _engine_kwargs.pop("pool_pre_ping", None)

engine = create_engine(settings.database_url, connect_args=_connect_args, **_engine_kwargs)


if _is_sqlite:

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _record):  # noqa: ANN001
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        # WAL permite 1 escritor + leitores concorrentes; o timeout evita "database
        # is locked" quando o servidor e um script de manutenção escrevem ao mesmo tempo.
        cur.execute("PRAGMA busy_timeout=30000")
        cur.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


class Base(DeclarativeBase):
    """Base declarativa comum a todos os modelos."""


def get_db() -> Iterator[Session]:
    """Dependência FastAPI: fornece uma sessão por request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Cria as tabelas a partir dos modelos (bootstrap de dev; produção usa Alembic)."""
    from app import models  # noqa: F401  (registra os modelos no metadata)

    Base.metadata.create_all(bind=engine)
