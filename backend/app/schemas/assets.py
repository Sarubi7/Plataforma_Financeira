"""Schemas de saída para ativos."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel

from app.schemas.envelope import SourceRef


class AssetRowOut(BaseModel):
    ticker: str
    name: str
    type: str
    sector: str | None
    universe_tier: int

    price: float | None = None
    change_pct: float | None = None
    volume: float | None = None
    market_cap: float | None = None
    week52_high: float | None = None
    week52_low: float | None = None

    ref_date: date | None = None
    fetched_at: datetime | None = None
    source: SourceRef | None = None
    stale: bool = False

    # fundamentos (fonte em `fundamentals_source`)
    pl: float | None = None
    pvp: float | None = None
    ev_ebitda: float | None = None
    dividend_yield: float | None = None
    roe: float | None = None
    roic: float | None = None
    net_margin: float | None = None
    net_debt_ebitda: float | None = None
    revenue_cagr_5y: float | None = None
    fundamental_score: float | None = None
    fundamentals_source: str | None = None
    fundamentals_as_of: date | None = None

    # valor justo (fonte: motor de Valuation — ver /companies/{ticker}/fair-value)
    consolidated_fair_value: float | None = None
    margin_of_safety_pct: float | None = None
    margin_of_safety_band: str | None = None


class MetricValueOut(BaseModel):
    key: str
    label: str
    value: float | None
    unit: str  # "pct" | "ratio" | "x" | "currency" | "shares"


class MetricGroupOut(BaseModel):
    title: str
    metrics: list[MetricValueOut]


class FundamentalsOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    source: SourceRef
    as_of: date | None
    fetched_at: datetime | None
    confidence: str
    methodology_version: str | None
    is_internal: bool
    note: str | None = None
    groups: list[MetricGroupOut]


class ValuationOut(BaseModel):
    ticker: str
    source: SourceRef
    as_of: date | None
    fetched_at: datetime | None
    multiples: list[MetricValueOut]
    note: str | None = None


class SnapshotBandOut(BaseModel):
    label: str  # "Saúde financeira" | "Crescimento" | "Endividamento"
    rating: str  # "Forte" | "Moderada" | "Fraca" ...
    basis: list[str]  # explicação: quais dados e cortes


class CompanyOverviewOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    subsector: str | None
    price: float | None
    change_pct: float | None
    market_cap: float | None
    week52_high: float | None
    week52_low: float | None
    price_source: SourceRef | None
    price_as_of: date | None
    key_metrics: list[MetricValueOut]
    snapshot: list[SnapshotBandOut]
    fundamentals_source: SourceRef | None
    fundamentals_as_of: date | None


class ScoreComponentOut(BaseModel):
    pillar: str
    weight: float
    raw: float | None
    normalized: float | None
    inputs: dict[str, float | None]


class ScoreOut(BaseModel):
    ticker: str
    score: float | None
    band: str
    methodology_version: str
    components: list[ScoreComponentOut]
    note: str | None = None


class ScreenerCriterion(BaseModel):
    metric: str
    op: str  # "gt" | "gte" | "lt" | "lte"
    value: float


class ScreenerResultOut(BaseModel):
    total_universe: int
    with_data: int
    matched: int
    criteria: list[ScreenerCriterion]
    items: list[AssetRowOut]


class CompareCellOut(BaseModel):
    key: str
    label: str
    unit: str
    a: float | None
    b: float | None
    better: str | None  # "a" | "b" | None


class CompareOut(BaseModel):
    a: AssetRowOut
    b: AssetRowOut
    rows: list[CompareCellOut]


class FinancialPeriodOut(BaseModel):
    fiscal_year: int
    fiscal_period: str
    period_end: date
    is_consolidated: bool
    revenue: float | None = None
    gross_profit: float | None = None
    ebit: float | None = None
    ebitda: float | None = None
    net_income: float | None = None
    equity: float | None = None
    gross_debt: float | None = None
    net_debt: float | None = None
    total_assets: float | None = None


class FinancialHistoryOut(BaseModel):
    ticker: str
    name: str
    source: SourceRef
    methodology_version: str | None
    periods: list[FinancialPeriodOut]
    note: str | None = None


class AssetListOut(BaseModel):
    total: int
    count: int
    items: list[AssetRowOut]


class MoverOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    price: float | None
    change_pct: float | None
    volume: float | None
    ref_date: date | None


class MoversOut(BaseModel):
    period: str
    as_of: date | None
    gainers: list[MoverOut]
    losers: list[MoverOut]
    most_active: list[MoverOut]


class MarketMapNodeOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    market_cap: float | None
    change_pct: float | None
    price: float | None


class MarketMapOut(BaseModel):
    period: str
    as_of: date | None
    has_market_cap: bool
    nodes: list[MarketMapNodeOut]
