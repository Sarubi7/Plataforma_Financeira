"""Carteiras do usuário.

MVP single-user: sem tabela de usuários. Uma ou mais carteiras.
``PortfolioSnapshot`` é append-only (base do gráfico de evolução e do "What Changed").
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Float,
    ForeignKey,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin, utcnow


class Portfolio(Base, TimestampMixin):
    __tablename__ = "portfolios"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    base_currency: Mapped[str] = mapped_column(String(3), default="BRL")
    is_default: Mapped[bool] = mapped_column(default=False)
    is_model_benchmark: Mapped[bool] = mapped_column(default=False)
    is_external_reference: Mapped[bool] = mapped_column(default=False)

    positions: Mapped[list[PortfolioPosition]] = relationship(
        back_populates="portfolio", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Portfolio {self.name!r}>"


class PortfolioPosition(Base, TimestampMixin):
    __tablename__ = "portfolio_positions"
    __table_args__ = (UniqueConstraint("portfolio_id", "asset_id", name="uq_portfolio_asset"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolios.id", ondelete="CASCADE"), index=True
    )
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"))

    quantity: Mapped[float] = mapped_column(Float)
    avg_price: Mapped[float | None] = mapped_column(Float, default=None)
    opened_at: Mapped[date | None] = mapped_column(Date, default=None)
    note: Mapped[str | None] = mapped_column(String(280), default=None)

    portfolio: Mapped[Portfolio] = relationship(back_populates="positions")
    asset: Mapped[Asset] = relationship()  # noqa: F821


class PortfolioSnapshot(Base):
    __tablename__ = "portfolio_snapshots"
    __table_args__ = (UniqueConstraint("portfolio_id", "date", name="uq_portfolio_snapshot_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolios.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[date] = mapped_column(Date, index=True)

    total_value: Mapped[float] = mapped_column(Float)
    total_cost: Mapped[float | None] = mapped_column(Float, default=None)
    result_abs: Mapped[float | None] = mapped_column(Float, default=None)
    result_pct: Mapped[float | None] = mapped_column(Float, default=None)
    positions_json: Mapped[dict | None] = mapped_column(JSON, default=None)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
