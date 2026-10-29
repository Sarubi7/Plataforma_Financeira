"""Schemas de saída da Carteira Quantitativa Ótima (Fase 7)."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel


class HoldingOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    weight_pct: float
    fundamental_score: float | None
    expected_return_pct: float
    risk_contribution_pct: float
    price: float | None


class SectorWeightOut(BaseModel):
    sector: str
    weight_pct: float


class ComparisonOut(BaseModel):
    label: str
    return_pct: float
    volatility_pct: float
    sharpe: float


class FrontierPointOut(BaseModel):
    volatility_pct: float
    return_pct: float


class OptimalPortfolioOut(BaseModel):
    method: str
    lookback_days: int
    as_of: date | None
    risk_free_annual_pct: float
    n_pool: int
    n_holdings: int
    data_ok: bool
    note: str | None
    methodology_version: str

    holdings: list[HoldingOut]
    sector_weights: list[SectorWeightOut]
    expected_return_pct: float
    expected_volatility_pct: float
    expected_sharpe: float
    avg_correlation: float | None
    comparison: list[ComparisonOut]
    frontier: list[FrontierPointOut]


# --- histórico (snapshots) ---------------------------------------------------
class AssetReturnOut(BaseModel):
    ticker: str
    weight_pct: float
    return_pct: float


class SnapshotPerformanceOut(BaseModel):
    """Desempenho HIPOTÉTICO (compra e segura, pesos do snapshot) desde a data."""

    days_elapsed: int
    end_date: date | None
    return_pct: float | None
    ibov_pct: float | None
    cdi_pct: float | None
    excess_vs_ibov_pp: float | None
    excess_vs_cdi_pp: float | None
    coverage_pct: float
    by_asset: list[AssetReturnOut]


class SnapshotSummaryOut(BaseModel):
    id: int
    created_at: datetime
    as_of: date
    trigger: str
    target_count: int
    lookback_days: int
    n_holdings: int
    methodology_version: str
    expected_return_pct: float
    expected_volatility_pct: float
    expected_sharpe: float
    top_holdings: list[str]
    performance: SnapshotPerformanceOut


class SnapshotDetailOut(SnapshotSummaryOut):
    portfolio: OptimalPortfolioOut


class SnapshotCreateOut(BaseModel):
    created: bool
    snapshot: SnapshotSummaryOut


class WeightChangeOut(BaseModel):
    ticker: str
    from_pct: float
    to_pct: float
    delta_pp: float


class PositionOut(BaseModel):
    ticker: str
    weight_pct: float


class CompareDeltaOut(BaseModel):
    expected_return_pct: float | None
    expected_volatility_pct: float | None
    expected_sharpe: float | None
    n_holdings: int


class SnapshotCompareOut(BaseModel):
    a: SnapshotSummaryOut
    b: SnapshotSummaryOut
    entered: list[PositionOut]
    exited: list[PositionOut]
    changed: list[WeightChangeOut]
    turnover_pct: float
    delta: CompareDeltaOut
    same_methodology: bool
