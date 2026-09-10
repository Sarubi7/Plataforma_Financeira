"""Ingestão de indicadores de FIIs (Fundamentus fii_resultado.php).

Traz Dividend Yield, P/VP e valor de mercado de todos os FIIs numa requisição.
FFO Yield, cap rate e vacância são expostos no snapshot mas ainda não persistidos
(exigiriam colunas próprias) — incremento futuro.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Asset, CompanyFundamentals
from app.models.base import utcnow
from app.models.logs import DataUpdateLog
from app.providers.base import DataNotFound, ProviderError
from app.providers.fundamentus import FundamentusProvider
from app.providers.registry import get_registry
from app.services.data_sources import source_id_by_key

_PERSIST = ("dividend_yield", "pvp", "market_cap")


@dataclass(slots=True)
class FiiRefreshResult:
    assets: int = 0
    updated: int = 0
    missing: list[str] = field(default_factory=list)
    error: str | None = None

    @property
    def status(self) -> str:
        if self.error and not self.updated:
            return "FAILED"
        return "PARTIAL" if self.missing else "SUCCESS"


def _provider() -> FundamentusProvider | None:
    for p in get_registry().fundamental_chain():
        if isinstance(p, FundamentusProvider):
            return p
    return None


def refresh_fii_fundamentals(
    db: Session, *, triggered_by: str = "SCHEDULE"
) -> FiiRefreshResult:
    provider = _provider()
    result = FiiRefreshResult()
    if provider is None:
        return result

    source_id = source_id_by_key(db, provider.key)
    assets = list(db.scalars(select(Asset).where(Asset.is_active.is_(True), Asset.type == "FII")))
    result.assets = len(assets)
    if not assets:
        return result

    log = DataUpdateLog(
        source_id=source_id, source_key=provider.key, entity="fii_fundamentals",
        scope="all", triggered_by=triggered_by,
    )
    db.add(log)
    db.commit()

    try:
        snaps = provider.get_fii_snapshots()
    except (ProviderError, DataNotFound) as exc:
        result.error = str(exc)
        log = db.merge(log)
        log.status = "FAILED"
        log.error_text = str(exc)[:1000]
        log.finished_at = utcnow()
        db.commit()
        return result

    for asset in assets:
        rec = snaps.get(asset.ticker)
        if not rec:
            result.missing.append(asset.ticker)
            continue
        row = db.get(CompanyFundamentals, (asset.id, provider.key))
        if row is None:
            row = CompanyFundamentals(asset_id=asset.id, source_key=provider.key)
            db.add(row)
        row.source_id = source_id
        row.fetched_at = utcnow()
        row.confidence = "medium"
        for m in _PERSIST:
            if rec.get(m) is not None:
                setattr(row, m, rec[m])
        result.updated += 1
    db.commit()

    log = db.merge(log)
    log.status = result.status
    log.rows_affected = result.updated
    log.finished_at = utcnow()
    db.commit()
    return result
