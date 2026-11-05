"""Ingestão do consenso de mercado — recalcula e persiste o snapshot diário de
preço-alvo/recomendações de analistas (Yahoo Finance) para o universo de
ações/units. Mesmo padrão de ``ingestion/valuation.py``; roda 1x por ativo,
pensado para a mesma cadência semanal.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Asset
from app.models.base import utcnow
from app.models.logs import DataUpdateLog
from app.services.consensus import compute_and_persist


@dataclass(slots=True)
class ConsensusRefreshResult:
    assets: int = 0
    computed: int = 0
    missing: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if self.computed == 0 and self.assets > 0:
            return "FAILED"
        return "PARTIAL" if self.missing else "SUCCESS"


def refresh_consensus(
    db: Session, tickers: list[str] | None = None, *, triggered_by: str = "SCHEDULE"
) -> ConsensusRefreshResult:
    query = (
        select(Asset)
        .options(selectinload(Asset.company))
        .where(Asset.is_active.is_(True), Asset.type.in_(("STOCK", "UNIT")))
    )
    if tickers:
        query = query.where(Asset.ticker.in_([t.upper() for t in tickers]))
    assets = list(db.scalars(query))
    result = ConsensusRefreshResult(assets=len(assets))
    if not assets:
        return result

    log = DataUpdateLog(
        source_key="yahoo_finance",
        entity="analyst_consensus",
        scope="all",
        triggered_by=triggered_by,
    )
    db.add(log)
    db.commit()

    for asset in assets:
        row = compute_and_persist(db, asset)
        if row is None:
            result.missing.append(asset.ticker)
        else:
            result.computed += 1
        db.commit()

    log = db.merge(log)
    log.status = result.status
    log.rows_affected = result.computed
    log.finished_at = utcnow()
    db.commit()
    return result
