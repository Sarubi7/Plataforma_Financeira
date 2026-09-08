"""Status dos dados e refresh sob demanda (botão 'Atualizar Dados')."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.ingestion.refresh import refresh_all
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
    triggered_by: str
    started_at: datetime
    finished_at: datetime
    status: str
    macro_ok: list[str]
    macro_failed: dict[str, str]
    index_ok: list[str]
    index_failed: dict[str, str]
    index_skipped: dict[str, str]
    price_assets: int
    price_quotes_updated: int
    price_failed: list[str]
    rows: int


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


@router.post("/refresh", response_model=RefreshResponse)
async def refresh(db: Session = Depends(get_db)) -> RefreshResponse:
    """Atualização incremental sob demanda (botão 'Atualizar Dados').

    Fase 1: macro + índices/câmbio/commodities. Fases seguintes adicionam preços
    do universo e recálculo incremental das métricas dependentes de preço.
    """
    started = datetime.now().astimezone()
    summary = await run_in_threadpool(refresh_all, db, triggered_by="USER")
    finished = datetime.now().astimezone()
    return RefreshResponse(
        triggered_by="USER",
        started_at=started,
        finished_at=finished,
        status=summary.status,
        macro_ok=summary.macro_ok,
        macro_failed=summary.macro_failed,
        index_ok=summary.index_ok,
        index_failed=summary.index_failed,
        index_skipped=summary.index_skipped,
        price_assets=summary.price_assets,
        price_quotes_updated=summary.price_quotes_updated,
        price_failed=summary.price_failed,
        rows=summary.rows,
    )
