"""Ingestão de indicadores macro/mercado a partir do provider de macro.

Estratégia: incremental. Busca a série a partir da última data já armazenada
(re-buscando o último ponto para capturar revisões). Nunca sobrescreve histórico
com valor diferente sem registrar — apenas atualiza se a fonte revisou.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MarketIndicator, MarketIndicatorHistory
from app.models.base import utcnow
from app.models.logs import DataUpdateLog
from app.providers.base import DataNotFound, MacroSeries, ProviderError
from app.providers.registry import get_registry
from app.services.data_sources import source_id_by_key

# Códigos de série (do provider macro) que viram indicadores exibíveis.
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


def _last_ref_date(db: Session, indicator_id: int) -> date | None:
    return db.scalar(
        select(MarketIndicatorHistory.ref_date)
        .where(MarketIndicatorHistory.indicator_id == indicator_id)
        .order_by(MarketIndicatorHistory.ref_date.desc())
        .limit(1)
    )


def _upsert_indicator(
    db: Session, code: str, series: MacroSeries, source_id: int | None
) -> MarketIndicator:
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == code))
    if ind is None:
        ind = MarketIndicator(
            code=code, name=series.name, unit=series.unit, category=series.category
        )
        db.add(ind)
        db.flush()
    ind.name, ind.unit, ind.category = series.name, series.unit, series.category
    ind.source_id = source_id
    return ind


def _write_history(
    db: Session, ind: MarketIndicator, series: MacroSeries, source_id: int | None
) -> int:
    existing = {
        h.ref_date: h
        for h in db.scalars(
            select(MarketIndicatorHistory).where(MarketIndicatorHistory.indicator_id == ind.id)
        )
    }
    written = 0
    for pt in series.points:
        row = existing.get(pt.ref_date)
        if row is None:
            db.add(
                MarketIndicatorHistory(
                    indicator_id=ind.id,
                    ref_date=pt.ref_date,
                    value=pt.value,
                    source_id=source_id,
                    fetched_at=series.fetched_at,
                )
            )
            written += 1
        elif row.value != pt.value:  # a fonte revisou o ponto
            row.value = pt.value
            row.fetched_at = series.fetched_at
            written += 1

    pts = sorted(series.points, key=lambda p: p.ref_date)
    if pts:
        last, prev = pts[-1], (pts[-2] if len(pts) > 1 else None)
        ind.latest_value = last.value
        ind.latest_ref_date = last.ref_date
        ind.latest_fetched_at = series.fetched_at
        if prev and prev.value:
            ind.latest_change_pct = (last.value / prev.value - 1) * 100
    return written


def refresh_macro(
    db: Session,
    codes: list[str] | None = None,
    *,
    triggered_by: str = "SCHEDULE",
    full: bool = False,
) -> RefreshResult:
    codes = codes or MACRO_INDICATOR_CODES
    provider = get_registry().macro()
    source_id = source_id_by_key(db, provider.key)
    result = RefreshResult()

    for code in codes:
        # O log é persistido antes do trabalho: se a coleta falhar, ele sobrevive
        # ao rollback das escritas parciais e é atualizado para FAILED.
        log = DataUpdateLog(
            source_id=source_id,
            source_key=provider.key,
            entity="macro",
            scope=code,
            triggered_by=triggered_by,
        )
        db.add(log)
        db.commit()
        try:
            ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == code))
            start: date | None = None
            if ind is not None and not full:
                last = _last_ref_date(db, ind.id)
                if last is not None:
                    start = last - timedelta(days=7)  # re-busca pequena janela

            series = provider.get_series(code, start=start)
            ind = _upsert_indicator(db, code, series, source_id)
            written = _write_history(db, ind, series, source_id)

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
