"""Ingestão do motor de Valuation — recalcula e persiste o snapshot diário de
valor justo (Graham, Owner Earnings, DCF, múltiplos, margem de segurança) para
o universo de ações/units com fundamentos disponíveis.

Chama o Yahoo Finance uma vez por ativo (beta, FCF, dívida) — mais lento que os
outros jobs; pensado para rodar após ``refresh-fundamentals``/``refresh-cvm``,
1x/semana (mesma cadência dos fundamentos, ver docs/00-visao-geral.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Asset
from app.models.base import utcnow
from app.models.logs import DataUpdateLog
from app.services.valuation import compute_and_persist


@dataclass(slots=True)
class ValuationRefreshResult:
    assets: int = 0
    computed: int = 0
    missing: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if self.computed == 0 and self.assets > 0:
            return "FAILED"
        return "PARTIAL" if self.missing else "SUCCESS"


def refresh_valuation(
    db: Session, tickers: list[str] | None = None, *, triggered_by: str = "SCHEDULE"
) -> ValuationRefreshResult:
    query = (
        select(Asset)
        .options(selectinload(Asset.company))
        .where(Asset.is_active.is_(True), Asset.type.in_(("STOCK", "UNIT")))
    )
    if tickers:
        query = query.where(Asset.ticker.in_([t.upper() for t in tickers]))
    assets = list(db.scalars(query))
    result = ValuationRefreshResult(assets=len(assets))
    if not assets:
        return result

    log = DataUpdateLog(
        source_key="internal_calc",
        entity="company_valuation",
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
