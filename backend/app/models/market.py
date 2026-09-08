"""Indicadores de mercado / macro (IBOV, IFIX, USD/BRL, Selic, CDI, IPCA, ...).

``MarketIndicatorHistory`` é append-only: uma linha por (indicador, data de
referência). ``MarketIndicator`` guarda o último valor para leitura rápida.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin


class MarketIndicator(Base, TimestampMixin):
    __tablename__ = "market_indicators"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Código interno: IBOV, IFIX, USDBRL, SELIC_META, SELIC_OVER, CDI, IPCA_12M, ...
    code: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    unit: Mapped[str] = mapped_column(String(20))  # points | BRL | % a.a. | % a.d. | index
    category: Mapped[str] = mapped_column(String(20))  # index | fx | rate | inflation | commodity

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), default=None
    )

    latest_value: Mapped[float | None] = mapped_column(Float, default=None)
    latest_ref_date: Mapped[date | None] = mapped_column(Date, default=None)
    latest_change_pct: Mapped[float | None] = mapped_column(Float, default=None)
    latest_fetched_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )

    history: Mapped[list[MarketIndicatorHistory]] = relationship(
        back_populates="indicator", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<MarketIndicator {self.code}={self.latest_value}>"


class MarketIndicatorHistory(Base):
    __tablename__ = "market_indicator_history"
    __table_args__ = (
        UniqueConstraint("indicator_id", "ref_date", name="uq_indicator_ref_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    indicator_id: Mapped[int] = mapped_column(
        ForeignKey("market_indicators.id", ondelete="CASCADE"), index=True
    )
    ref_date: Mapped[date] = mapped_column(Date, index=True)
    value: Mapped[float] = mapped_column(Float)

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), default=None
    )
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    indicator: Mapped[MarketIndicator] = relationship(back_populates="history")
