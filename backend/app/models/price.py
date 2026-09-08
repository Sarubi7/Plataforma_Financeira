"""Preços de ativos. ``AssetPriceHistory`` é append-only (OHLCV diário)."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AssetPriceHistory(Base):
    __tablename__ = "asset_price_history"
    __table_args__ = (
        UniqueConstraint("asset_id", "date", "source_id", name="uq_price_asset_date_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[date] = mapped_column(Date, index=True)

    open: Mapped[float | None] = mapped_column(Float, default=None)
    high: Mapped[float | None] = mapped_column(Float, default=None)
    low: Mapped[float | None] = mapped_column(Float, default=None)
    close: Mapped[float | None] = mapped_column(Float, default=None)
    adj_close: Mapped[float | None] = mapped_column(Float, default=None)
    volume: Mapped[float | None] = mapped_column(Float, default=None)

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), default=None
    )
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AssetPriceLatest(Base):
    """Cotação mais recente por ativo (leitura rápida; sobrescrita a cada refresh)."""

    __tablename__ = "asset_price_latest"

    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True
    )
    ref_date: Mapped[date] = mapped_column(Date)
    price: Mapped[float | None] = mapped_column(Float, default=None)
    change_abs: Mapped[float | None] = mapped_column(Float, default=None)
    change_pct: Mapped[float | None] = mapped_column(Float, default=None)
    volume: Mapped[float | None] = mapped_column(Float, default=None)
    day_high: Mapped[float | None] = mapped_column(Float, default=None)
    day_low: Mapped[float | None] = mapped_column(Float, default=None)
    week52_high: Mapped[float | None] = mapped_column(Float, default=None)
    week52_low: Mapped[float | None] = mapped_column(Float, default=None)

    # Preenchidos por refresh_asset_info (mais lento; roda no seed e semanalmente).
    market_cap: Mapped[float | None] = mapped_column(Float, default=None)
    shares_outstanding: Mapped[float | None] = mapped_column(Float, default=None)
    market_cap_source_key: Mapped[str | None] = mapped_column(String(50), default=None)
    market_cap_fetched_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), default=None
    )
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    stale: Mapped[bool] = mapped_column(default=False)
    source_key: Mapped[str | None] = mapped_column(String(50), default=None)
