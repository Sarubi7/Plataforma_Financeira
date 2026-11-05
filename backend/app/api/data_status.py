"""Status dos dados e refresh sob demanda (botão 'Atualizar Dados')."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.ingestion.refresh import (
    full_refresh_running,
    run_autorefresh_in_background,
    run_full_refresh_in_background,
)
from app.models.logs import DataUpdateLog

router = APIRouter(prefix="/data", tags=["data"])


class SourceStatus(BaseModel):
    source_key: str
    entity: str
    last_run: datetime | None
    last_success: datetime | None
    status: str
    rows_affected: int
    error_text: str | None = None


class RefreshResponse(BaseModel):
    status: str  # STARTED | RUNNING
    detail: str
    running: bool


@router.get("/status", response_model=list[SourceStatus])
def data_status(db: Session = Depends(get_db)) -> list[SourceStatus]:
    """Última execução por (fonte, entidade)."""
    pairs = db.execute(
        select(DataUpdateLog.source_key, DataUpdateLog.entity).distinct()
    ).all()

    out: list[SourceStatus] = []
    for source_key, entity in pairs:
        last = db.scalar(
            select(DataUpdateLog)
            .where(DataUpdateLog.source_key == source_key, DataUpdateLog.entity == entity)
            .order_by(DataUpdateLog.started_at.desc())
            .limit(1)
        )
        last_success = db.scalar(
            select(func.max(DataUpdateLog.finished_at)).where(
                DataUpdateLog.source_key == source_key,
                DataUpdateLog.entity == entity,
                DataUpdateLog.status == "SUCCESS",
            )
        )
        out.append(
            SourceStatus(
                source_key=source_key,
                entity=entity,
                last_run=last.started_at if last else None,
                last_success=last_success,
                status=last.status if last else "UNKNOWN",
                rows_affected=last.rows_affected if last else 0,
                error_text=last.error_text if last else None,
            )
        )
    return out


def _refresh_running(db: Session) -> bool:
    """Algum job de mercado começou e ainda não terminou."""
    rows = db.execute(
        select(DataUpdateLog.started_at, DataUpdateLog.finished_at)
        .where(DataUpdateLog.entity.in_(("prices", "macro", "market_indices")))
        .order_by(DataUpdateLog.started_at.desc())
        .limit(3)
    ).all()
    return any(started and finished is None for started, finished in rows)


@router.get("/refresh/status", response_model=RefreshResponse)
def refresh_status(db: Session = Depends(get_db)) -> RefreshResponse:
    running = _refresh_running(db)
    return RefreshResponse(
        status="RUNNING" if running else "IDLE",
        running=running,
        detail="Atualização em andamento." if running else "Sem atualização em andamento.",
    )


@router.post("/refresh", response_model=RefreshResponse, status_code=202)
def refresh(db: Session = Depends(get_db)) -> RefreshResponse:
    """Dispara a atualização incremental de mercado em background e retorna já.

    Com o universo completo da B3 o refresh leva minutos; o front acompanha o
    progresso por ``GET /data/status``. A primeira execução baixa o histórico
    inteiro dos papéis novos e é bem mais demorada.
    """
    if _refresh_running(db):
        return RefreshResponse(
            status="RUNNING", running=True, detail="Já há uma atualização em andamento."
        )
    from app.config import settings

    if settings.env == "test":  # nos testes roda síncrono (SQLite em memória)
        from app.ingestion.refresh import refresh_all

        refresh_all(db, triggered_by="USER")
        return RefreshResponse(status="STARTED", running=False, detail="Concluída.")

    run_autorefresh_in_background(SessionLocal, triggered_by="USER")
    return RefreshResponse(
        status="STARTED", running=True,
        detail="Atualização iniciada. Acompanhe em Status dos Dados.",
    )


@router.get("/refresh/full/status", response_model=RefreshResponse)
def refresh_full_status() -> RefreshResponse:
    running = full_refresh_running()
    return RefreshResponse(
        status="RUNNING" if running else "IDLE",
        running=running,
        detail="Atualização completa em andamento." if running else "Sem atualização em andamento.",
    )


@router.post("/refresh/full", response_model=RefreshResponse, status_code=202)
def refresh_full(db: Session = Depends(get_db)) -> RefreshResponse:
    """Dispara a atualização completa (universo, mercado, fundamentos, CVM,
    market cap, valor justo, consenso e Dividend Yield de BDR/ETF) em background.

    Bem mais lenta que ``POST /data/refresh`` (~25-35 min, 1 requisição por ativo
    em alguns passos) — pensada para rodar sob demanda, não todo dia.
    """
    if full_refresh_running():
        return RefreshResponse(
            status="RUNNING", running=True, detail="Já há uma atualização completa em andamento."
        )
    from app.config import settings

    if settings.env == "test":  # nos testes roda síncrono (SQLite em memória)
        from app.ingestion.refresh import run_full_refresh

        run_full_refresh(db, triggered_by="USER")
        return RefreshResponse(status="STARTED", running=False, detail="Concluída.")

    run_full_refresh_in_background(SessionLocal, triggered_by="USER")
    return RefreshResponse(
        status="STARTED", running=True,
        detail="Atualização completa iniciada (~25-35 min). Acompanhe em Status dos Dados.",
    )
