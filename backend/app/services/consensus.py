"""Orquestra o ConsensusEngine: busca preço-alvo e distribuição de
recomendações no Yahoo Finance, calcula desconto/prêmio e confiabilidade, e
persiste o snapshot diário. Fórmulas: docs/01-metodologia.md §19.

Mesma política de ``services/valuation.py``: nunca inventa dado ausente — se o
Yahoo não cobre o ativo, o snapshot simplesmente não é criado.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import METHODOLOGY_VERSION
from app.engines.consensus import ConsensusResult, RecommendationCounts, build_consensus
from app.models import AnalystConsensus, Asset, AssetPriceLatest
from app.models.base import utcnow
from app.providers.base import DataNotFound, ProviderUnavailable
from app.providers.registry import get_registry
from app.providers.yahoo import YahooFinanceProvider

_UNIVERSE_TYPES = ("STOCK", "UNIT")


def _yahoo_provider() -> YahooFinanceProvider | None:
    for p in get_registry().market_chain():
        if isinstance(p, YahooFinanceProvider):
            return p
    return None


def compute_consensus(db: Session, asset: Asset) -> ConsensusResult | None:
    """Calcula o consenso de ``asset``. Não persiste — ver ``compute_and_persist``."""
    if asset.type not in _UNIVERSE_TYPES:
        return None

    price_row = db.get(AssetPriceLatest, asset.id)
    price = price_row.price if price_row else None
    if price is None:
        return None

    provider = _yahoo_provider()
    if provider is None:
        return None
    symbol = asset.yahoo_symbol or f"{asset.ticker}.SA"
    try:
        vals = provider.get_valuation_fields(symbol)
    except (ProviderUnavailable, DataNotFound):
        return None
    if vals.get("targetMeanPrice") is None and vals.get("numberOfAnalystOpinions") is None:
        return None  # Yahoo não cobre analistas para este ativo

    try:
        trend_rows = provider.get_recommendations_trend(symbol)
    except ProviderUnavailable:
        trend_rows = []
    trend = [RecommendationCounts(**r) for r in trend_rows]

    return build_consensus(
        price,
        target_mean=vals.get("targetMeanPrice"),
        target_median=vals.get("targetMedianPrice"),
        target_high=vals.get("targetHighPrice"),
        target_low=vals.get("targetLowPrice"),
        n_analysts=vals.get("numberOfAnalystOpinions"),
        recommendation_mean=vals.get("recommendationMean"),
        trend_rows=trend,
    )


def compute_and_persist(db: Session, asset: Asset) -> AnalystConsensus | None:
    r = compute_consensus(db, asset)
    if r is None:
        return None
    today = date.today()
    row = db.scalar(
        select(AnalystConsensus).where(
            AnalystConsensus.asset_id == asset.id, AnalystConsensus.as_of == today
        )
    )
    if row is None:
        row = AnalystConsensus(asset_id=asset.id, as_of=today)
        db.add(row)
    row.computed_at = utcnow()
    row.methodology_version = METHODOLOGY_VERSION
    row.price_at_calc = r.price
    row.target_mean = r.target_mean
    row.target_median = r.target_median
    row.target_high = r.target_high
    row.target_low = r.target_low
    row.n_analysts = r.n_analysts
    row.recommendation_mean = r.recommendation_mean
    row.recommendation_label = r.recommendation_label
    row.discount_vs_mean_pct = r.discount_vs_mean_pct
    row.discount_vs_median_pct = r.discount_vs_median_pct
    row.discount_vs_high_pct = r.discount_vs_high_pct
    row.discount_vs_low_pct = r.discount_vs_low_pct
    row.discount_band = r.discount_band
    row.relative_range_pct = r.relative_range_pct
    row.mean_median_gap_pct = r.mean_median_gap_pct
    row.reliability = r.reliability
    row.reliability_reasons_json = r.reliability_reasons or None
    row.distribution_json = asdict(r.current_distribution) if r.current_distribution else None
    row.trend_json = [asdict(t) for t in r.trend]
    return row


def load_consensus(db: Session, asset_ids: list[int]) -> dict[int, AnalystConsensus]:
    """Snapshot mais recente por ativo (entre os ids pedidos)."""
    if not asset_ids:
        return {}
    rows = db.scalars(
        select(AnalystConsensus)
        .where(AnalystConsensus.asset_id.in_(asset_ids))
        .order_by(AnalystConsensus.asset_id, AnalystConsensus.as_of.desc())
    ).all()
    out: dict[int, AnalystConsensus] = {}
    for row in rows:
        out.setdefault(row.asset_id, row)
    return out
