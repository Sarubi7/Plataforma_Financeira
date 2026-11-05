"""Snapshot diário de consenso de mercado (preço-alvo/recomendações de
analistas, via Yahoo Finance). Append-only — uma linha por ativo e dia, mesma
lógica de ``company_valuations``. Fórmulas: docs/01-metodologia.md §19.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import utcnow


class AnalystConsensus(Base):
    __tablename__ = "analyst_consensus"
    __table_args__ = (UniqueConstraint("asset_id", "as_of", name="uq_consensus_asset_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    as_of: Mapped[date] = mapped_column(Date, index=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    methodology_version: Mapped[str | None] = mapped_column(String(20), default=None)

    price_at_calc: Mapped[float | None] = mapped_column(Float, default=None)
    target_mean: Mapped[float | None] = mapped_column(Float, default=None)
    target_median: Mapped[float | None] = mapped_column(Float, default=None)
    target_high: Mapped[float | None] = mapped_column(Float, default=None)
    target_low: Mapped[float | None] = mapped_column(Float, default=None)
    n_analysts: Mapped[int | None] = mapped_column(Integer, default=None)

    recommendation_mean: Mapped[float | None] = mapped_column(Float, default=None)
    recommendation_label: Mapped[str | None] = mapped_column(String(20), default=None)

    discount_vs_mean_pct: Mapped[float | None] = mapped_column(Float, default=None)
    discount_vs_median_pct: Mapped[float | None] = mapped_column(Float, default=None)
    discount_vs_high_pct: Mapped[float | None] = mapped_column(Float, default=None)
    discount_vs_low_pct: Mapped[float | None] = mapped_column(Float, default=None)
    discount_band: Mapped[str | None] = mapped_column(String(30), default=None)

    # proxy de dispersão — (alvo_max - alvo_min)/alvo_médio — NÃO é desvio-padrão real
    relative_range_pct: Mapped[float | None] = mapped_column(Float, default=None)
    mean_median_gap_pct: Mapped[float | None] = mapped_column(Float, default=None)

    # alta | moderada | baixa | insuficiente
    reliability: Mapped[str] = mapped_column(String(15), default="insuficiente")
    reliability_reasons_json: Mapped[list | None] = mapped_column(JSON, default=None)

    # distribuição de recomendações do período atual + tendência (4 meses) — bruto, para a UI
    distribution_json: Mapped[dict | None] = mapped_column(JSON, default=None)
    trend_json: Mapped[list | None] = mapped_column(JSON, default=None)
