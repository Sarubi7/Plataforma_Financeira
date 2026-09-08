"""Ativos negociáveis (tickers)."""

from __future__ import annotations

from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin

# Tipos suportados no MVP
ASSET_TYPES = ("STOCK", "UNIT", "ETF", "BDR", "FII")


class Asset(Base, TimestampMixin):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(15), unique=True, index=True)
    yahoo_symbol: Mapped[str | None] = mapped_column(String(20), default=None)
    name: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(10), index=True)
    currency: Mapped[str] = mapped_column(String(3), default="BRL")

    # 1 = fundamentos completos, 2 = parciais, 3 = só mercado. Ver docs/00-visao-geral.md
    universe_tier: Mapped[int] = mapped_column(Integer, default=3, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    # ACTIVE | DELISTED | SUSPENDED
    status: Mapped[str] = mapped_column(String(15), default="ACTIVE")
    first_trade_date: Mapped[date | None] = mapped_column(Date, default=None)

    company_id: Mapped[int | None] = mapped_column(
        ForeignKey("companies.id", ondelete="SET NULL"), default=None
    )
    company: Mapped[Company | None] = relationship(back_populates="assets")  # noqa: F821

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Asset {self.ticker}>"
