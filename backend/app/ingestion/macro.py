"""Ingestão de indicadores macro (Selic, CDI, câmbio, IPCA).

Estratégia: incremental, com re-busca de uma pequena janela para capturar
revisões. Cadeia de providers por código (IBGE para IPCA, BACEN para o resto),
com fallback automático.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion._common import last_ref_date, upsert_indicator_history
from app.models import MarketIndicator
from app.models.base import utcnow
from app.models.logs import DataUpdateLog
from app.providers.base import DataNotFound, MacroDataProvider, MacroSeries, ProviderError
from app.providers.registry import get_registry
from app.services.data_sources import source_id_by_key

MACRO_INDICATOR_CODES = [
    "SELIC_META",
    "SELIC_OVER",
    "CDI_DAILY",
    "USDBRL",
    "IPCA_12M",
    "IPCA_MONTH",
]


@dataclass(slots=True)
class RefreshResult:
    ok: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    rows: int = 0

    @property
    def status(self) -> str:
        if not self.failed:
            return "SUCCESS"
        return "FAILED" if not self.ok else "PARTIAL"


def _fetch_with_fallback(
    db: Session, code: str, providers: list[MacroDataProvider], *, full: bool
) -> tuple[MacroSeries, MacroDataProvider]:
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == code))
    start: date | None = None
    if ind is not None and not full:
        last = last_ref_date(db, ind.id)
        if last is not None:
            start = last - timedelta(days=7)

    last_err: Exception | None = None
    for provider in providers:
        try:
            return provider.get_series(code, start=start), provider
        except (ProviderError, DataNotFound) as exc:
            last_err = exc
    raise last_err or DataNotFound(f"Nenhum provider disponível para {code}")


def refresh_macro(
    db: Session,
    codes: list[str] | None = None,
    *,
    triggered_by: str = "SCHEDULE",
    full: bool = False,
) -> RefreshResult:
    codes = codes or MACRO_INDICATOR_CODES
    registry = get_registry()
    result = RefreshResult()

    for code in codes:
        providers = registry.macro_for(code)
        log = DataUpdateLog(
            source_key=providers[0].key if providers else "unknown",
            entity="macro",
            scope=code,
            triggered_by=triggered_by,
        )
        db.add(log)
        db.commit()

        if not providers:
            log.status = "FAILED"
            log.error_text = f"Nenhum provider de macro conhece o código {code!r}."
            log.finished_at = utcnow()
            db.commit()
            result.failed[code] = log.error_text
            continue

        try:
            series, provider = _fetch_with_fallback(db, code, providers, full=full)
            source_id = source_id_by_key(db, provider.key)
            written = upsert_indicator_history(
                db,
                code=code,
                name=series.name,
                unit=series.unit,
                category=series.category,
                points=[(p.ref_date, p.value) for p in series.points],
                source_id=source_id,
                fetched_at=series.fetched_at,
            )
            log.source_key = provider.key
            log.source_id = source_id
            log.status = "SUCCESS"
            log.rows_affected = written
            log.finished_at = utcnow()
            result.ok.append(code)
            result.rows += written
            db.commit()
        except (ProviderError, DataNotFound) as exc:
            db.rollback()
            log.status = "FAILED"
            log.error_text = str(exc)[:1000]
            log.finished_at = utcnow()
            db.commit()
            result.failed[code] = str(exc)

    return result
