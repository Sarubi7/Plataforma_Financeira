"""Schemas da Matriz de Oportunidades (cruzamento de valuation, consenso,
carteiras monitoradas e fundamentos)."""

from __future__ import annotations

from pydantic import BaseModel


class PortfolioHoldingOut(BaseModel):
    portfolio_id: int
    portfolio_name: str
    kind: str  # minha_carteira | modelo | consultor
    weight_pct: float


class OpportunityRowOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    price: float | None

    margin_of_safety_pct: float | None
    margin_of_safety_band: str | None
    discount_vs_median_pct: float | None
    discount_band: str | None
    recommendation_label: str | None
    n_analysts: int | None
    reliability: str | None

    fundamental_score: float | None

    holdings: list[PortfolioHoldingOut]
    n_portfolios: int
    held_by_own: bool
    held_by_model: bool
    n_consultant_holdings: int

    classification: str
    classification_reasons: list[str]


class OpportunityMatrixOut(BaseModel):
    total: int
    items: list[OpportunityRowOut]
    note: str
