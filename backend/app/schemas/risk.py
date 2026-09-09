"""Schemas de saída do Risk Center."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class RiskAlertOut(BaseModel):
    severity: str
    title: str
    detail: str


class UnderwaterPoint(BaseModel):
    date: date
    dd: float


class SectorWeight(BaseModel):
    sector: str
    weight: float


class ConcentrationOut(BaseModel):
    top1: float
    top3: float
    top5: float
    hhi: float
    by_sector: list[SectorWeight]


class CorrelationPair(BaseModel):
    a: str
    b: str
    rho: float


class CorrelationOut(BaseModel):
    tickers: list[str]
    matrix: list[list[float]]
    high_pairs: list[CorrelationPair]
    avg: float | None


class NamedComponent(BaseModel):
    name: str
    weight: float
    value: float


class DiversificationOut(BaseModel):
    score: float
    components: list[NamedComponent]


class RiskScoreOut(BaseModel):
    value: float
    band: str
    components: list[NamedComponent]


class RiskContribution(BaseModel):
    ticker: str
    weight: float
    risk_contribution: float


class RiskOut(BaseModel):
    window_days: int
    as_of: date | None
    n_assets: int
    n_analyzed: int
    data_sufficient: bool
    methodology_version: str
    note: str | None

    volatility_annual_pct: float | None
    return_annual_pct: float | None
    risk_free_annual_pct: float | None
    risk_free_label: str
    sharpe: float | None
    beta: float | None

    max_drawdown_pct: float | None
    drawdown_peak: date | None
    drawdown_trough: date | None
    drawdown_recovered: bool
    underwater: list[UnderwaterPoint]

    concentration: ConcentrationOut | None
    correlation: CorrelationOut | None
    diversification: DiversificationOut | None
    risk_score: RiskScoreOut | None
    contributions: list[RiskContribution]
    alerts: list[RiskAlertOut]
