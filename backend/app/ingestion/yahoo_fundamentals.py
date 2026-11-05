"""Dividend Yield de BDRs e ETFs via Yahoo Finance.

BDRs são recibos de empresas estrangeiras (sem CVM) e ETFs são fundos — nenhum
dos dois é coberto pelo Fundamentus (só ações/units da B3), então ficam sem
nenhuma linha de fundamentos (ver docs/known-issues.md). O Yahoo Finance
(``Ticker.info``) cobre os dois via o símbolo ``.SA`` da B3 — usado aqui só
como último recurso nesses dois tipos; nunca disputa prioridade com CVM/
Fundamentus nos tipos que eles já cobrem (ver SOURCE_PRIORITY em
app/services/fundamentals.py).

Usa ``trailingAnnualDividendYield`` (fração, proventos pagos nos últimos 12
meses / preço) em vez de ``dividendYield`` (percentual, frequentemente uma
estimativa forward-looking do Yahoo) — mais perto da metodologia trailing do
Fundamentus. Job caro (1 requisição HTTP por ativo): roda só na atualização
completa (``atualizar-tudo``), não no botão rápido "Atualizar Dados".
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Asset, CompanyFundamentals
from app.models.base import utcnow
from app.models.logs import DataUpdateLog
from app.providers.base import DataNotFound, ProviderUnavailable
from app.providers.registry import get_registry
from app.providers.yahoo import YahooFinanceProvider
from app.services.data_sources import source_id_by_key

_TYPES = ("BDR", "ETF")
SOURCE_KEY = "yahoo_finance"


@dataclass(slots=True)
class YahooFundamentalsResult:
    assets: int = 0
    updated: int = 0
    missing: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if self.assets and not self.updated:
            return "FAILED"
        return "PARTIAL" if self.missing else "SUCCESS"


def _provider() -> YahooFinanceProvider | None:
    for p in get_registry().market_chain():
        if isinstance(p, YahooFinanceProvider):
            return p
    return None


def refresh_bdr_etf_dividend_yield(
    db: Session, *, triggered_by: str = "SCHEDULE"
) -> YahooFundamentalsResult:
    provider = _provider()
    result = YahooFundamentalsResult()
    if provider is None:
        return result

    source_id = source_id_by_key(db, SOURCE_KEY)
    assets = list(
        db.scalars(select(Asset).where(Asset.is_active.is_(True), Asset.type.in_(_TYPES)))
    )
    result.assets = len(assets)
    if not assets:
        return result

    log = DataUpdateLog(
        source_id=source_id, source_key=SOURCE_KEY, entity="yahoo_fundamentals",
        scope="all", triggered_by=triggered_by,
    )
    db.add(log)
    db.commit()

    for asset in assets:
        symbol = asset.yahoo_symbol or f"{asset.ticker}.SA"
        try:
            vals = provider.get_valuation_fields(symbol)
        except (ProviderUnavailable, DataNotFound):
            result.missing.append(asset.ticker)
            continue

        dy = vals.get("trailingAnnualDividendYield")
        if dy is None:
            result.missing.append(asset.ticker)
            continue

        row = db.get(CompanyFundamentals, (asset.id, SOURCE_KEY))
        if row is None:
            row = CompanyFundamentals(asset_id=asset.id, source_key=SOURCE_KEY)
            db.add(row)
        row.source_id = source_id
        row.fetched_at = utcnow()
        row.confidence = "low"  # fonte não-oficial, não é a metodologia trailing do Fundamentus
        row.dividend_yield = dy
        result.updated += 1

    db.commit()
    log = db.merge(log)
    log.status = result.status
    log.rows_affected = result.updated
    log.finished_at = utcnow()
    db.commit()
    return result
