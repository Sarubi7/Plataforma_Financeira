"""Indicadores fundamentalistas por ativo e por fonte.

Uma linha por (asset_id, source_key). Fontes:
- ``fundamentus``   — indicadores prontos (metodologia da fonte)
- ``internal_calc`` — calculados pelo FundamentalDataEngine a partir da CVM (Fase 2.4)

O front pode exibir as duas; o cross-check aponta divergências.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# Nomes das métricas numéricas (para serialização genérica na API).
FUNDAMENTAL_METRICS: tuple[str, ...] = (
    "pl", "pvp", "psr", "p_ebit", "p_ativo", "ev_ebit", "ev_ebitda", "dividend_yield",
    "gross_margin", "ebit_margin", "ebitda_margin", "net_margin", "roe", "roic", "roa",
    "revenue_cagr_5y", "revenue_growth_yoy", "ebitda_growth_yoy", "net_income_growth_yoy",
    "net_debt_equity", "net_debt_ebitda", "interest_coverage", "current_ratio",
    "lpa", "vpa",
    "market_cap", "enterprise_value", "shares_outstanding",
    "revenue_ttm", "revenue_q", "ebit_ttm", "ebit_q", "net_income_ttm", "net_income_q",
    "total_assets", "equity", "gross_debt", "cash", "net_debt",
)


def _col() -> Mapped[float | None]:
    return mapped_column(Float, default=None)


class CompanyFundamentals(Base):
    __tablename__ = "company_fundamentals"

    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True
    )
    source_key: Mapped[str] = mapped_column(String(30), primary_key=True)

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), default=None
    )
    ref_date: Mapped[date | None] = mapped_column(Date, default=None)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confidence: Mapped[str] = mapped_column(String(10), default="medium")  # high|medium|low
    methodology_version: Mapped[str | None] = mapped_column(String(20), default=None)

    fundamental_score: Mapped[float | None] = mapped_column(Float, default=None)
    score_components: Mapped[dict | None] = mapped_column(JSON, default=None)

    # --- valuation ---
    pl: Mapped[float | None] = _col()
    pvp: Mapped[float | None] = _col()
    psr: Mapped[float | None] = _col()
    p_ebit: Mapped[float | None] = _col()
    p_ativo: Mapped[float | None] = _col()
    ev_ebit: Mapped[float | None] = _col()
    ev_ebitda: Mapped[float | None] = _col()
    dividend_yield: Mapped[float | None] = _col()

    # --- rentabilidade ---
    gross_margin: Mapped[float | None] = _col()
    ebit_margin: Mapped[float | None] = _col()
    ebitda_margin: Mapped[float | None] = _col()
    net_margin: Mapped[float | None] = _col()
    roe: Mapped[float | None] = _col()
    roic: Mapped[float | None] = _col()
    roa: Mapped[float | None] = _col()

    # --- crescimento ---
    revenue_cagr_5y: Mapped[float | None] = _col()
    revenue_growth_yoy: Mapped[float | None] = _col()
    ebitda_growth_yoy: Mapped[float | None] = _col()
    net_income_growth_yoy: Mapped[float | None] = _col()

    # --- endividamento / liquidez ---
    net_debt_equity: Mapped[float | None] = _col()
    net_debt_ebitda: Mapped[float | None] = _col()
    interest_coverage: Mapped[float | None] = _col()
    current_ratio: Mapped[float | None] = _col()

    # --- por ação ---
    lpa: Mapped[float | None] = _col()
    vpa: Mapped[float | None] = _col()

    # --- agregados financeiros (moeda cheia) ---
    market_cap: Mapped[float | None] = _col()
    enterprise_value: Mapped[float | None] = _col()
    shares_outstanding: Mapped[float | None] = _col()
    revenue_ttm: Mapped[float | None] = _col()
    revenue_q: Mapped[float | None] = _col()
    ebit_ttm: Mapped[float | None] = _col()
    ebit_q: Mapped[float | None] = _col()
    net_income_ttm: Mapped[float | None] = _col()
    net_income_q: Mapped[float | None] = _col()
    total_assets: Mapped[float | None] = _col()
    equity: Mapped[float | None] = _col()
    gross_debt: Mapped[float | None] = _col()
    cash: Mapped[float | None] = _col()
    net_debt: Mapped[float | None] = _col()

    def metrics(self) -> dict[str, float | None]:
        return {m: getattr(self, m) for m in FUNDAMENTAL_METRICS}
