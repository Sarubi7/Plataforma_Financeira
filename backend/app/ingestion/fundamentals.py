"""Ingestão de fundamentos (Fundamentus).

resultado.php dá os indicadores de todo o universo em 1 requisição; detalhes.php
enriquece cada ticker com nº de ações, agregados 12m/trimestre, dívida e data-base
(uma requisição por ativo — job semanal, não o botão "Atualizar").
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Asset, AssetPriceLatest, CompanyFundamentals
from app.models.base import utcnow
from app.models.logs import DataUpdateLog
from app.providers.base import DataNotFound, FundamentalDetail, ProviderError
from app.providers.fundamentus import FundamentusProvider
from app.providers.registry import get_registry
from app.services.data_sources import source_id_by_key

_DETAIL_PAUSE = 0.3  # s entre requisições de detalhes.php


@dataclass(slots=True)
class FundamentalsRefreshResult:
    assets: int = 0
    updated: int = 0
    from_detail: int = 0
    missing: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)

    @property
    def status(self) -> str:
        if self.failed and not self.updated:
            return "FAILED"
        return "PARTIAL" if (self.failed or self.missing) else "SUCCESS"


def _get_provider() -> FundamentusProvider | None:
    for p in get_registry().fundamental_chain():
        if isinstance(p, FundamentusProvider):
            return p
    return None


def _derive(
    rec: dict[str, float | None], detail: FundamentalDetail | None
) -> dict[str, float | None]:
    """Calcula o que dá para derivar dos dados do Fundamentus."""
    out = dict(rec)
    ev = out.get("enterprise_value")
    ev_ebitda = out.get("ev_ebitda")
    if ev and ev_ebitda:
        ebitda_ttm = ev / ev_ebitda
        nd = out.get("net_debt")
        if nd is not None and ebitda_ttm:
            out["net_debt_ebitda"] = nd / ebitda_ttm
    ni = out.get("net_income_ttm")
    ta = out.get("total_assets")
    if ni is not None and ta:
        out["roa"] = ni / ta
    return out


_CLASS_WORD = {"3": "ON", "4": "PN", "5": "PNA", "6": "PNB", "7": "PNC", "11": "UNT"}
# tokens de classe/segmento que o Fundamentus cola no nome da empresa
_NAME_TAIL = {
    "ON", "PN", "PNA", "PNB", "PNC", "UNT", "N1", "N2", "NM", "MA", "M1",
    "ED", "EJ", "EB", "DRN", "S/A", "SA", "S.A.", "SA.", "-",
}


def _clean_company_name(raw: str) -> str:
    """'JHSF PART ON NM' -> 'JHSF Part' ; 'MARCOPOLO PN' -> 'Marcopolo'."""
    tokens = raw.replace(",", " ").split()
    while tokens and tokens[-1].upper() in _NAME_TAIL:
        tokens.pop()
    if not tokens:
        tokens = raw.split()
    out: list[str] = []
    for i, tok in enumerate(tokens):
        if i == 0 and tok.isupper() and 2 <= len(tok) <= 6:
            out.append(tok)  # preserva sigla ("JHSF", "WEG", "CSN")
        else:
            out.append(tok.capitalize())
    return " ".join(out)


def _enrich_identity(db: Session, asset: Asset, detail: FundamentalDetail) -> None:
    """Preenche nome do ativo e setor/subsetor da empresa quando ainda faltam.

    Não sobrescreve dados curados (nome != ticker já indica curadoria ou
    enriquecimento anterior; setor já definido é mantido)."""
    from app.services.sector_map import map_fundamentus_sector

    clean = _clean_company_name(detail.company_name) if detail.company_name else None

    if clean and (not asset.name or asset.name == asset.ticker):
        suffix = _CLASS_WORD.get(asset.ticker[4:], "")
        asset.name = f"{clean} {suffix}".strip()

    if asset.company is None:
        return
    comp = asset.company
    if clean and (not comp.trade_name or comp.trade_name == _root(asset.ticker)):
        comp.trade_name = clean
        comp.corporate_name = comp.corporate_name or clean
    mapped = map_fundamentus_sector(detail.sector)
    if mapped and not comp.sector:
        comp.sector = mapped
        comp.segment = comp.segment or mapped
        comp.is_financial = mapped in {"Bancos", "Serviços Financeiros"}
    if detail.subsector and not comp.subsector:
        comp.subsector = detail.subsector


def _root(ticker: str) -> str:
    return ticker[:4]


def _apply(row: CompanyFundamentals, data: dict[str, float | None]) -> None:
    from app.models import FUNDAMENTAL_METRICS

    for m in FUNDAMENTAL_METRICS:
        if m in data and data[m] is not None:
            setattr(row, m, data[m])


def refresh_fundamentals(
    db: Session,
    tickers: list[str] | None = None,
    *,
    triggered_by: str = "SCHEDULE",
    with_detail: bool = True,
) -> FundamentalsRefreshResult:
    provider = _get_provider()
    result = FundamentalsRefreshResult()
    if provider is None:
        return result

    source_id = source_id_by_key(db, provider.key)

    stmt = select(Asset).where(
        Asset.is_active.is_(True), Asset.type.in_(("STOCK", "UNIT"))
    )
    if tickers:
        stmt = stmt.where(Asset.ticker.in_([t.upper() for t in tickers]))
    assets = list(db.scalars(stmt))
    result.assets = len(assets)
    if not assets:
        return result

    log = DataUpdateLog(
        source_id=source_id, source_key=provider.key, entity="fundamentals",
        scope="all" if not tickers else ",".join(t.upper() for t in tickers)[:120],
        triggered_by=triggered_by,
    )
    db.add(log)
    db.commit()

    try:
        snapshots = provider.get_all_snapshots(force=True)
    except (ProviderError, DataNotFound) as exc:
        log.status = "FAILED"
        log.error_text = str(exc)[:1000]
        log.finished_at = utcnow()
        db.commit()
        result.failed["resultado.php"] = str(exc)
        return result

    for asset in assets:
        rec: dict[str, float | None] = {}
        snap = snapshots.get(asset.ticker)
        if snap:
            rec.update(snap.indicators)

        detail: FundamentalDetail | None = None
        if with_detail:
            try:
                detail = provider.get_detail(asset.ticker)
                time.sleep(_DETAIL_PAUSE)
            except (ProviderError, DataNotFound) as exc:
                if not snap:
                    result.failed[asset.ticker] = str(exc)
                    continue

        if detail:
            result.from_detail += 1
            _enrich_identity(db, asset, detail)
            rec.update({k: v for k, v in detail.indicators.items() if v is not None})
            rec["market_cap"] = detail.market_cap
            rec["enterprise_value"] = detail.enterprise_value
            rec["shares_outstanding"] = detail.shares_outstanding
            rec["revenue_ttm"] = detail.revenue_ttm
            rec["revenue_q"] = detail.revenue_q
            rec["ebit_ttm"] = detail.ebit_ttm
            rec["ebit_q"] = detail.ebit_q
            rec["net_income_ttm"] = detail.net_income_ttm
            rec["net_income_q"] = detail.net_income_q
            rec["total_assets"] = detail.total_assets
            rec["equity"] = detail.equity or rec.get("equity")
            rec["gross_debt"] = detail.gross_debt
            rec["cash"] = detail.cash
            rec["net_debt"] = detail.net_debt

        if not rec:
            result.missing.append(asset.ticker)
            continue

        rec = _derive(rec, detail)

        row = db.get(CompanyFundamentals, (asset.id, provider.key))
        if row is None:
            row = CompanyFundamentals(asset_id=asset.id, source_key=provider.key)
            db.add(row)
        row.source_id = source_id
        row.ref_date = detail.ref_date if detail else None
        row.fetched_at = utcnow()
        row.confidence = "medium"
        row.methodology_version = None
        _apply(row, rec)
        result.updated += 1

        # completa o market cap do snapshot de preço quando o Yahoo não trouxe
        if rec.get("market_cap"):
            pl_row = db.get(AssetPriceLatest, asset.id)
            if pl_row is not None and pl_row.market_cap is None:
                pl_row.market_cap = rec["market_cap"]
                pl_row.market_cap_source_key = provider.key
                pl_row.market_cap_fetched_at = utcnow()

        db.commit()

    # recalcula os Fundamental Scores (percentis dependem de todo o universo)
    try:
        from app.engines.scoring import compute_fundamental_scores

        compute_fundamental_scores(db)
    except Exception as exc:  # noqa: BLE001 — score não deve derrubar a ingestão
        result.failed["scoring"] = str(exc)

    log.status = result.status
    log.rows_affected = result.updated
    log.finished_at = utcnow()
    db.commit()
    return result
