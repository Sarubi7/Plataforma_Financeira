"""Schemas do motor de Valuation (Graham, Owner Earnings, DCF, múltiplos)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from app.schemas.envelope import SourceRef


class MultiplesFairValueOut(BaseModel):
    pl: float | None = None
    pvp: float | None = None
    ev_ebitda: float | None = None


class DcfScenariosOut(BaseModel):
    bear: float | None = None
    base: float | None = None
    bull: float | None = None


class FairValueOut(BaseModel):
    ticker: str
    as_of: date
    sector_class: str  # non_financial | financial
    price: float | None

    graham_fair_value: float | None
    owner_earnings: float | None = Field(
        default=None,
        description="Proxy de Owner Earnings = FCF reportado (Yahoo, não-oficial).",
    )
    owner_earnings_yield: float | None

    wacc: float | None
    terminal_growth: float | None
    dcf: DcfScenariosOut
    reverse_dcf_implied_growth: float | None = Field(
        default=None,
        description="Crescimento de FCF implícito no preço atual (WACC/terminal_growth padrão).",
    )

    multiples: MultiplesFairValueOut
    consolidated_fair_value: float | None
    margin_of_safety_pct: float | None
    margin_of_safety_band: str | None

    confidence: str
    methodology_version: str | None
    source: SourceRef
    notes: list[str]
    inputs: dict


class DcfAssumptionsIn(BaseModel):
    growth_bear: float | None = Field(default=None, ge=-0.5, le=1.0)
    growth_base: float | None = Field(default=None, ge=-0.5, le=1.0)
    growth_bull: float | None = Field(default=None, ge=-0.5, le=1.0)
    terminal_growth: float | None = Field(default=None, ge=-0.05, le=0.08)
    projection_years: int | None = Field(default=None, ge=3, le=10)


class DcfOut(BaseModel):
    ticker: str
    price: float | None
    wacc: float | None
    terminal_growth: float | None
    projection_years: int
    growth_scenarios: dict[str, float]
    dcf: DcfScenariosOut
    margin_of_safety_base_pct: float | None
    margin_of_safety_base_band: str | None
    note: str


class ValuationRankingItemOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    price: float | None
    market_cap: float | None
    consolidated_fair_value: float | None
    margin_of_safety_pct: float | None
    margin_of_safety_band: str | None
    confidence: str
    fundamental_score: float | None = Field(
        default=None,
        description="Score de qualidade (0-100, docs/01-metodologia.md §14) — combine com a "
        "margem de segurança; desconto alto sem qualidade costuma ser empresa em dificuldade.",
    )
    as_of: date


class ValuationRankingOut(BaseModel):
    total: int
    items: list[ValuationRankingItemOut]
    note: str
