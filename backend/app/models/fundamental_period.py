"""Períodos financeiros normalizados (a partir das demonstrações da CVM).

Uma linha por (company_id, period_type, fiscal_year, fiscal_period). Valores em
moeda cheia (BRL), já com a escala aplicada. Trimestres são DISCRETOS (ITR
de-cumulado). É a base do histórico de fundamentos e do cálculo próprio.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import utcnow

# Linhas canônicas guardadas por período.
PERIOD_FIELDS = (
    "revenue", "cogs", "gross_profit", "opex", "ebit", "financial_result",
    "pretax_income", "income_tax", "net_income", "d_a", "ebitda",
    "total_assets", "current_assets", "cash", "short_term_investments",
    "equity", "gross_debt", "net_debt",
)


class FundamentalPeriod(Base):
    __tablename__ = "fundamental_periods"
    __table_args__ = (
        UniqueConstraint(
            "company_id", "period_type", "fiscal_year", "fiscal_period",
            name="uq_fund_period",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    period_type: Mapped[str] = mapped_column(String(10))  # ANNUAL | QUARTER
    fiscal_year: Mapped[int] = mapped_column()
    fiscal_period: Mapped[str] = mapped_column(String(4))  # FY | Q1..Q4
    period_end: Mapped[date] = mapped_column(Date, index=True)

    is_consolidated: Mapped[bool] = mapped_column(Boolean, default=True)
    cvm_version: Mapped[int | None] = mapped_column(default=None)
    source_key: Mapped[str] = mapped_column(String(20), default="cvm")
    methodology_version: Mapped[str | None] = mapped_column(String(20), default=None)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    revenue: Mapped[float | None] = mapped_column(Float, default=None)
    cogs: Mapped[float | None] = mapped_column(Float, default=None)
    gross_profit: Mapped[float | None] = mapped_column(Float, default=None)
    opex: Mapped[float | None] = mapped_column(Float, default=None)
    ebit: Mapped[float | None] = mapped_column(Float, default=None)
    financial_result: Mapped[float | None] = mapped_column(Float, default=None)
    pretax_income: Mapped[float | None] = mapped_column(Float, default=None)
    income_tax: Mapped[float | None] = mapped_column(Float, default=None)
    net_income: Mapped[float | None] = mapped_column(Float, default=None)
    d_a: Mapped[float | None] = mapped_column(Float, default=None)
    ebitda: Mapped[float | None] = mapped_column(Float, default=None)

    total_assets: Mapped[float | None] = mapped_column(Float, default=None)
    current_assets: Mapped[float | None] = mapped_column(Float, default=None)
    cash: Mapped[float | None] = mapped_column(Float, default=None)
    short_term_investments: Mapped[float | None] = mapped_column(Float, default=None)
    equity: Mapped[float | None] = mapped_column(Float, default=None)
    gross_debt: Mapped[float | None] = mapped_column(Float, default=None)
    net_debt: Mapped[float | None] = mapped_column(Float, default=None)

    def values(self) -> dict[str, float | None]:
        return {f: getattr(self, f) for f in PERIOD_FIELDS}
