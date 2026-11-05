"""Schemas do consenso de mercado (preço-alvo e recomendações de analistas)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from app.schemas.envelope import SourceRef


class RecommendationCountsOut(BaseModel):
    period: str
    strong_buy: int
    buy: int
    hold: int
    sell: int
    strong_sell: int
    total: int
    distribution_pct: dict[str, float]


class ConsensusOut(BaseModel):
    ticker: str
    as_of: date
    price: float | None

    target_mean: float | None
    target_median: float | None
    target_high: float | None
    target_low: float | None
    n_analysts: int | None

    recommendation_mean: float | None
    recommendation_label: str | None

    discount_vs_mean_pct: float | None
    discount_vs_median_pct: float | None
    discount_vs_high_pct: float | None = None
    discount_vs_low_pct: float | None = None
    discount_band: str | None

    relative_range_pct: float | None = Field(
        default=None,
        description="(alvo_máx - alvo_mín) / alvo_médio — proxy de dispersão; NÃO é desvio-padrão "
        "(o Yahoo não expõe os valores individuais de cada analista).",
    )
    mean_median_gap_pct: float | None

    reliability: str
    reliability_reasons: list[str]

    current_distribution: RecommendationCountsOut | None
    trend: list[RecommendationCountsOut]

    methodology_version: str | None
    source: SourceRef
    notes: list[str]


class ConsensusRankingItemOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    price: float | None
    target_mean: float | None
    target_median: float | None = None
    discount_vs_mean_pct: float | None
    discount_vs_median_pct: float | None = None
    discount_band: str | None
    n_analysts: int | None
    recommendation_label: str | None
    reliability: str
    fundamental_score: float | None = None
    market_cap: float | None = None
    as_of: date


class ConsensusRankingOut(BaseModel):
    total: int
    items: list[ConsensusRankingItemOut]
    note: str


class ConsensusSummaryOut(BaseModel):
    n_assets: int
    n_discount_above_20: int
    n_discount_above_40: int
    avg_potential_pct: float | None
    n_positive_consensus: int
    n_high_reliability: int
    as_of: date | None
