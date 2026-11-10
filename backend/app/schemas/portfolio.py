"""Schemas de carteira."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class PortfolioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class PortfolioPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)


class PositionInput(BaseModel):
    ticker: str
    quantity: float = Field(gt=0)
    avg_price: float | None = Field(default=None, gt=0)
    note: str | None = Field(default=None, max_length=280)


class PositionBulkItem(BaseModel):
    ticker: str
    quantity: float | None = Field(default=None, gt=0)
    avg_price: float | None = Field(default=None, gt=0)


class PositionsBulkInput(BaseModel):
    items: list[PositionBulkItem] = Field(min_length=1, max_length=200)


class PositionOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    quantity: float
    avg_price: float | None
    price: float | None
    ref_date: date | None
    value: float | None
    cost: float | None
    result_abs: float | None
    result_pct: float | None
    weight: float | None


class PortfolioSummaryOut(BaseModel):
    id: int
    name: str
    is_default: bool
    is_model_benchmark: bool = False
    is_external_reference: bool = False
    total_value: float
    total_cost: float | None
    result_abs: float | None
    result_pct: float | None
    n_assets: int
    n_priced: int
    as_of: date | None
    positions: list[PositionOut]


class PositionsBulkOut(BaseModel):
    updated: int
    not_found: list[str]
    portfolio: PortfolioSummaryOut


class PortfolioListItem(BaseModel):
    id: int
    name: str
    is_default: bool
    is_model_benchmark: bool = False
    is_external_reference: bool = False
    n_assets: int
    total_value: float
    result_pct: float | None


class PerfPoint(BaseModel):
    date: date
    portfolio: float
    ibov: float | None = None
    cdi: float | None = None


class PerformanceOut(BaseModel):
    period: str
    start: date | None = None
    points: list[PerfPoint]
    methodology: str | None = None
    note: str | None = None


class CompositionSlice(BaseModel):
    label: str
    value: float
    weight: float


class CompositionOut(BaseModel):
    by_asset: list[CompositionSlice]
    by_sector: list[CompositionSlice]


# --- otimização de pesos (máx. Sharpe) ---------------------------------------
class OptimizedHoldingOut(BaseModel):
    ticker: str
    name: str
    price: float | None
    current_quantity: float
    current_value: float | None
    current_weight_pct: float | None
    target_weight_pct: float | None
    target_quantity: float | None
    target_value: float | None
    included: bool
    exclude_reason: str | None = None


class PortfolioOptimizeOut(BaseModel):
    data_ok: bool
    note: str | None
    n_assets: int
    n_included: int
    lookback_days: int
    as_of: date | None
    capital_considered: float
    weight_cap_pct: float
    risk_free_annual_pct: float | None
    current_return_pct: float | None
    current_volatility_pct: float | None
    current_sharpe: float | None
    optimized_return_pct: float | None
    optimized_volatility_pct: float | None
    optimized_sharpe: float | None
    avg_correlation: float | None
    holdings: list[OptimizedHoldingOut]
    methodology: str


# --- comparação de carteiras -------------------------------------------------
class CompareHolding(BaseModel):
    ticker: str
    weight_pct: float


class CompareItemOut(BaseModel):
    id: int
    name: str
    n_assets: int
    total_value: float
    result_pct: float | None
    data_sufficient: bool
    note: str | None
    window_days: int | None
    as_of: date | None
    volatility_annual_pct: float | None
    return_annual_pct: float | None
    risk_free_annual_pct: float | None
    sharpe: float | None
    beta: float | None
    max_drawdown_pct: float | None
    top3_concentration_pct: float | None
    hhi: float | None
    n_sectors: int | None
    avg_correlation: float | None
    diversification_score: float | None
    risk_score: float | None
    risk_band: str | None
    period_return_pct: float | None
    top_holdings: list[CompareHolding]


class CompareBenchmarks(BaseModel):
    ibov_pct: float | None
    cdi_pct: float | None


class IdMatrix(BaseModel):
    ids: list[int]
    matrix: list[list[float]]


class PortfolioCompareOut(BaseModel):
    window: int
    period: str
    common_start: date | None
    as_of: date | None
    windows_differ: bool
    items: list[CompareItemOut]
    benchmarks: CompareBenchmarks
    #: [{date, p<id>: base100, ibov, cdi}] — chaves dinâmicas
    series: list[dict]
    correlation: IdMatrix
    overlap: IdMatrix
    methodology: str
