"""Ingestão de índices, câmbio spot e commodities via Yahoo Finance.

Yahoo é não-oficial: internacionais e commodities são *best-effort* — se a fonte
não responder, o indicador fica sem atualização (status PARTIAL), sem derrubar a
ingestão nem inventar dado.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion._common import last_ref_date, upsert_indicator_history
from app.models import MarketIndicator
from app.models.base import utcnow
from app.models.logs import DataUpdateLog
from app.providers.base import DataNotFound, ProviderError
from app.providers.registry import get_registry
from app.providers.yahoo import BEST_EFFORT_CODES, INDEX_SYMBOLS
from app.services.data_sources import source_id_by_key

# Ordem de ingestão. IBOV é crítico; o resto é best-effort.
MARKET_INDEX_CODES = [
    "IBOV",
    "IFIX",
    "USDBRL_SPOT",
    "SP500",
    "NASDAQ",
    "DOW",
    "VIX",
    "GOLD",
    "WTI",
    "BRENT",
]
_SOFT = BEST_EFFORT_CODES | {"IFIX", "USDBRL_SPOT"}


@dataclass(slots=True)
class RefreshResult:
    ok: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)  # falhas críticas
    skipped: dict[str, str] = field(default_factory=dict)  # best-effort indisponível
    rows: int = 0

    @property
    def status(self) -> str:
        if self.failed:
            return "FAILED" if not self.ok else "PARTIAL"
        return "PARTIAL" if self.skipped else "SUCCESS"


def refresh_market_indices(
    db: Session,
    codes: list[str] | None = None,
    *,
    triggered_by: str = "SCHEDULE",
    full: bool = False,
) -> RefreshResult:
    codes = codes or MARKET_INDEX_CODES
    provider = get_registry().primary("market")
    result = RefreshResult()
    if provider is None:
        # Nenhum provider de mercado configurado — nada a fazer (não é falha de dado).
        return result

    source_id = source_id_by_key(db, provider.key)

    for code in codes:
        if code not in INDEX_SYMBOLS:
            result.failed[code] = f"Símbolo Yahoo não mapeado para {code!r}."
            continue
        yahoo_symbol, name, unit, category = INDEX_SYMBOLS[code]
        soft = code in _SOFT

        log = DataUpdateLog(
            source_id=source_id,
            source_key=provider.key,
            entity="market_index",
            scope=code,
            triggered_by=triggered_by,
        )
        db.add(log)
        db.commit()

        try:
            ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == code))
            start = None
            if ind is not None and not full:
                last = last_ref_date(db, ind.id)
                if last is not None:
                    start = last - timedelta(days=7)

            hist = provider.get_history(yahoo_symbol, start=start)
            points = [(b.bar_date, b.close) for b in hist.bars if b.close is not None]
            if not points:
                raise DataNotFound(f"Sem pontos para {yahoo_symbol}")

            written = upsert_indicator_history(
                db,
                code=code,
                name=name,
                unit=unit,
                category=category,
                points=points,
                source_id=source_id,
                fetched_at=hist.fetched_at,
            )
            log.status = "SUCCESS"
            log.rows_affected = written
            log.finished_at = utcnow()
            result.ok.append(code)
            result.rows += written
            db.commit()
        except (ProviderError, DataNotFound) as exc:
            db.rollback()
            log.status = "PARTIAL" if soft else "FAILED"
            log.error_text = (f"[best-effort] {exc}" if soft else str(exc))[:1000]
            log.finished_at = utcnow()
            db.commit()
            (result.skipped if soft else result.failed)[code] = str(exc)

    return result
