"""Consenso de mercado — preço-alvo e recomendações de analistas (Yahoo
Finance). Módulos 1-3 do briefing "Consenso de Mercado & Preço Justo". Ver
docs/01-metodologia.md §19.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import AnalystConsensus, Asset
from app.schemas.consensus import (
    ConsensusOut,
    ConsensusRankingItemOut,
    ConsensusRankingOut,
    ConsensusSummaryOut,
    RecommendationCountsOut,
)
from app.services.assets import asset_sector
from app.services.consensus import compute_and_persist, load_consensus
from app.services.data_sources import source_ref
from app.services.fundamentals import load_fundamentals

router = APIRouter(tags=["consensus"])

_RANKING_SORTABLE = (
    "price",
    "target_mean",
    "target_median",
    "discount_vs_mean_pct",
    "discount_vs_median_pct",
    "n_analysts",
    "fundamental_score",
    "market_cap",
)


def _sort_items(items: list, key: str, order: str) -> list:
    """Ordena por ``key``; itens sem o campo (None) sempre ficam no fim,
    independente da direção — não faz sentido "maior/menor que ausente"."""
    with_value = [i for i in items if getattr(i, key) is not None]
    without_value = [i for i in items if getattr(i, key) is None]
    with_value.sort(key=lambda i: getattr(i, key), reverse=(order == "desc"))
    return with_value + without_value


def _resolve(db: Session, ticker: str) -> Asset:
    asset = db.scalar(
        select(Asset).options(selectinload(Asset.company)).where(Asset.ticker == ticker.upper())
    )
    if asset is None:
        raise HTTPException(404, f"Ativo {ticker!r} não encontrado.")
    return asset


def _counts_out(d: dict | None) -> RecommendationCountsOut | None:
    if not d:
        return None
    total = d["strong_buy"] + d["buy"] + d["hold"] + d["sell"] + d["strong_sell"]
    dist = (
        {
            "strong_buy": round(d["strong_buy"] / total * 100, 1),
            "buy": round(d["buy"] / total * 100, 1),
            "hold": round(d["hold"] / total * 100, 1),
            "sell": round(d["sell"] / total * 100, 1),
            "strong_sell": round(d["strong_sell"] / total * 100, 1),
        }
        if total
        else {}
    )
    return RecommendationCountsOut(**d, total=total, distribution_pct=dist)


def _row_to_out(ticker: str, row: AnalystConsensus) -> ConsensusOut:
    notes = [
        "Preço-alvo e recomendações são AGREGADOS do Yahoo Finance (fonte não-oficial): não há, "
        "nesta fonte, os valores individuais de cada analista nem a instituição responsável.",
        "Amplitude relativa (alvo máx. − alvo mín.) / alvo médio é um proxy de dispersão — NÃO é "
        "desvio-padrão real (exigiria a amostra completa, indisponível).",
    ]
    if row.n_analysts is not None and row.n_analysts < 3:
        notes.append("Menos de 3 analistas: confiabilidade marcada como insuficiente.")
    return ConsensusOut(
        ticker=ticker,
        as_of=row.as_of,
        price=row.price_at_calc,
        target_mean=row.target_mean,
        target_median=row.target_median,
        target_high=row.target_high,
        target_low=row.target_low,
        n_analysts=row.n_analysts,
        recommendation_mean=row.recommendation_mean,
        recommendation_label=row.recommendation_label,
        discount_vs_mean_pct=row.discount_vs_mean_pct,
        discount_vs_median_pct=row.discount_vs_median_pct,
        discount_vs_high_pct=row.discount_vs_high_pct,
        discount_vs_low_pct=row.discount_vs_low_pct,
        discount_band=row.discount_band,
        relative_range_pct=row.relative_range_pct,
        mean_median_gap_pct=row.mean_median_gap_pct,
        reliability=row.reliability,
        reliability_reasons=row.reliability_reasons_json or [],
        current_distribution=_counts_out(row.distribution_json),
        trend=[c for c in (_counts_out(t) for t in (row.trend_json or [])) if c is not None],
        methodology_version=row.methodology_version,
        source=source_ref("yahoo_finance"),
        notes=notes,
    )


@router.get("/companies/{ticker}/consensus", response_model=ConsensusOut)
def company_consensus(ticker: str, db: Session = Depends(get_db)) -> ConsensusOut:
    asset = _resolve(db, ticker)
    row = load_consensus(db, [asset.id]).get(asset.id)
    if row is None or row.as_of < date.today():
        fresh = compute_and_persist(db, asset)
        if fresh is not None:
            db.commit()
            row = fresh
    if row is None:
        raise HTTPException(404, "Sem cobertura de analistas no Yahoo Finance para este ativo.")
    return _row_to_out(asset.ticker, row)


@router.get("/consensus/ranking", response_model=ConsensusRankingOut)
def consensus_ranking(
    db: Session = Depends(get_db),
    limit: int = Query(20, ge=1, le=200),
    sort: str = Query("discount_vs_mean_pct", pattern=f"^({'|'.join(_RANKING_SORTABLE)})$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    min_analysts: int = Query(0, ge=0),
    min_reliability: str | None = Query(None, pattern="^(alta|moderada|baixa|insuficiente)$"),
    sector: str | None = None,
    search: str | None = None,
    min_market_cap: float = Query(0.0, ge=0),
) -> ConsensusRankingOut:
    """Ranking de maior desconto sobre o preço-alvo — mesma lógica de
    /valuation/ranking: desconto alto sozinho não é sinal de oportunidade, por
    isso traz confiabilidade e Fundamental Score ao lado."""
    _RELIABILITY_RANK = {"insuficiente": 0, "baixa": 1, "moderada": 2, "alta": 3}
    assets = list(
        db.scalars(
            select(Asset)
            .options(selectinload(Asset.company))
            .where(Asset.is_active.is_(True), Asset.type.in_(("STOCK", "UNIT")))
        )
    )
    consensus = load_consensus(db, [a.id for a in assets])
    fundamentals = load_fundamentals(db, [a.id for a in assets])
    by_id = {a.id: a for a in assets}

    items = []
    for aid, row in consensus.items():
        if row.discount_vs_mean_pct is None:
            continue
        if row.n_analysts is not None and row.n_analysts < min_analysts:
            continue
        if (
            min_reliability
            and _RELIABILITY_RANK[row.reliability] < _RELIABILITY_RANK[min_reliability]
        ):
            continue
        a = by_id[aid]
        sec = asset_sector(a)
        if sector and sec != sector:
            continue
        if search:
            s = search.strip().lower()
            if s not in a.ticker.lower() and s not in (a.name or "").lower():
                continue
        f = fundamentals.get(aid)
        market_cap = f.market_cap if f else None
        if market_cap is not None and market_cap < min_market_cap:
            continue
        items.append(
            ConsensusRankingItemOut(
                ticker=a.ticker,
                name=a.name,
                sector=sec,
                price=row.price_at_calc,
                target_mean=row.target_mean,
                target_median=row.target_median,
                discount_vs_mean_pct=row.discount_vs_mean_pct,
                discount_vs_median_pct=row.discount_vs_median_pct,
                discount_band=row.discount_band,
                n_analysts=row.n_analysts,
                recommendation_label=row.recommendation_label,
                reliability=row.reliability,
                fundamental_score=f.fundamental_score if f else None,
                market_cap=market_cap,
                as_of=row.as_of,
            )
        )
    items = _sort_items(items, sort, order)
    return ConsensusRankingOut(
        total=len(items),
        items=items[:limit],
        note=(
            "Ranking do snapshot mais recente de cada ativo (atualizado por "
            "'python -m scripts.manage refresh-consensus'). Consenso de analistas, não "
            "recomendação de investimento — combine com confiabilidade e fundamentos."
        ),
    )


@router.get("/consensus/summary", response_model=ConsensusSummaryOut)
def consensus_summary(db: Session = Depends(get_db)) -> ConsensusSummaryOut:
    assets = list(
        db.scalars(
            select(Asset.id).where(Asset.is_active.is_(True), Asset.type.in_(("STOCK", "UNIT")))
        )
    )
    rows = list(load_consensus(db, assets).values())
    covered = [r for r in rows if r.discount_vs_mean_pct is not None]
    as_of = max((r.as_of for r in covered), default=None)
    pcts = [r.discount_vs_mean_pct for r in covered if r.discount_vs_mean_pct is not None]
    return ConsensusSummaryOut(
        n_assets=len(covered),
        n_discount_above_20=sum(1 for p in pcts if p >= 20),
        n_discount_above_40=sum(1 for p in pcts if p >= 40),
        avg_potential_pct=round(sum(pcts) / len(pcts), 2) if pcts else None,
        n_positive_consensus=sum(
            1 for r in covered if r.recommendation_mean is not None and r.recommendation_mean < 2.5
        ),
        n_high_reliability=sum(1 for r in covered if r.reliability == "alta"),
        as_of=as_of,
    )
