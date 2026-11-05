"""Snapshot de valor justo por ativo. ``company_valuations`` é append-only (uma
linha por ativo e dia) — permite, no futuro, histórico de margem de segurança
("ficou significativamente mais barata"). Fórmulas: docs/01-metodologia.md §18.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import utcnow


class CompanyValuation(Base):
    __tablename__ = "company_valuations"
    __table_args__ = (UniqueConstraint("asset_id", "as_of", name="uq_valuation_asset_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    as_of: Mapped[date] = mapped_column(Date, index=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    methodology_version: Mapped[str | None] = mapped_column(String(20), default=None)

    # non_financial | financial — determina quais métodos são aplicados (§18)
    sector_class: Mapped[str] = mapped_column(String(20), default="non_financial")
    price_at_calc: Mapped[float | None] = mapped_column(Float, default=None)

    graham_fair_value: Mapped[float | None] = mapped_column(Float, default=None)
    owner_earnings: Mapped[float | None] = mapped_column(Float, default=None)
    owner_earnings_yield: Mapped[float | None] = mapped_column(Float, default=None)

    wacc: Mapped[float | None] = mapped_column(Float, default=None)
    terminal_growth: Mapped[float | None] = mapped_column(Float, default=None)
    dcf_fair_value_bear: Mapped[float | None] = mapped_column(Float, default=None)
    dcf_fair_value_base: Mapped[float | None] = mapped_column(Float, default=None)
    dcf_fair_value_bull: Mapped[float | None] = mapped_column(Float, default=None)
    reverse_dcf_implied_growth: Mapped[float | None] = mapped_column(Float, default=None)

    multiples_fair_value_pl: Mapped[float | None] = mapped_column(Float, default=None)
    multiples_fair_value_pvp: Mapped[float | None] = mapped_column(Float, default=None)
    multiples_fair_value_ev_ebitda: Mapped[float | None] = mapped_column(Float, default=None)

    consolidated_fair_value: Mapped[float | None] = mapped_column(Float, default=None)
    margin_of_safety_pct: Mapped[float | None] = mapped_column(Float, default=None)
    margin_of_safety_band: Mapped[str | None] = mapped_column(String(30), default=None)

    # low|medium|high — quantos métodos tinham insumo suficiente
    confidence: Mapped[str] = mapped_column(String(10), default="low")
    # fontes e insumos brutos usados (explicabilidade — "Como foi calculado?")
    inputs_json: Mapped[dict | None] = mapped_column(JSON, default=None)
