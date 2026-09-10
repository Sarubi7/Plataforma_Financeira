"""Aplicação FastAPI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api import api_router
from app.config import settings
from app.database import SessionLocal, init_db
from app.services.data_sources import ensure_data_sources


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Em produção, as tabelas vêm do Alembic (`alembic upgrade head`). Em dev,
    # criamos direto dos modelos por conveniência. ensure_data_sources é
    # idempotente e roda nos dois casos.
    if not settings.is_production:
        init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
    try:
        from app.ingestion.refresh import maybe_autorefresh_on_startup

        maybe_autorefresh_on_startup(SessionLocal)
    except Exception:  # noqa: BLE001 — nunca impedir o boot da API
        pass
    yield


app = FastAPI(
    title="Plataforma de Inteligência Financeira — API",
    version=__version__,
    summary="Backend de dados, cálculos e ingestão. Conteúdo informacional; não é recomendação.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/", tags=["health"])
def root() -> dict:
    return {
        "name": "Plataforma de Inteligência Financeira",
        "version": __version__,
        "docs": "/docs",
        "disclaimer": "Conteúdo informacional. Não constitui recomendação de investimento.",
    }
