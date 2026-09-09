"""Schemas de saída da Carteira Quantitativa Ótima (Fase 7)."""

from __future__ import annotations

from datetime import date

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
