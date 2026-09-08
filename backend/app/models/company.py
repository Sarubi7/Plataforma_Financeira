"""Empresas (emissores). Um emissor pode ter vários ativos (PETR3/PETR4)."""

from __future__ import annotations

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin


class Company(Base, TimestampMixin):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    cvm_code: Mapped[str | None] = mapped_column(String(20), unique=True, index=True, default=None)
    cnpj: Mapped[str | None] = mapped_column(String(20), index=True, default=None)
    corporate_name: Mapped[str] = mapped_column(String(200))
    trade_name: Mapped[str | None] = mapped_column(String(200), default=None)

    # Taxonomia setorial própria e versionada (seed em data/seeds/sectors.csv).
    sector: Mapped[str | None] = mapped_column(String(80), index=True, default=None)
    subsector: Mapped[str | None] = mapped_column(String(80), default=None)
    segment: Mapped[str | None] = mapped_column(String(80), index=True, default=None)

    is_financial: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str | None] = mapped_column(String(2000), default=None)

    assets: Mapped[list[Asset]] = relationship(back_populates="company")  # noqa: F821

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Company {self.trade_name or self.corporate_name}>"
