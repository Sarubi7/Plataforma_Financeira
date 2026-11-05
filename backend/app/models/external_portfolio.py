"""Carteiras públicas de consultores/corretoras, importadas de agregadores (Mais
Retorno, Suno etc.). Cada registro é só a METADADOS de proveniência — a composição
em si vive numa `Portfolio` real (`is_external_reference=True`), reaproveitando
toda a infraestrutura de comparação/risco/performance já existente.

NÃO é dado oficial: resulta de extração de texto (parser best-effort) de matéria
jornalística pública, sempre revisada pelo usuário antes de salvar (nunca
auto-importado silenciosamente). Ver docs/known-issues.md.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin


class ExternalPortfolio(Base, TimestampMixin):
    __tablename__ = "external_portfolios"
    __table_args__ = (UniqueConstraint("house", "reference_month", name="uq_external_house_month"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolios.id", ondelete="CASCADE"), unique=True
    )
    house: Mapped[str] = mapped_column(String(80))
    source_name: Mapped[str] = mapped_column(String(60))
    source_url: Mapped[str] = mapped_column(String(500))
    reference_month: Mapped[date] = mapped_column(Date, index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    portfolio: Mapped[Portfolio] = relationship()  # noqa: F821

    def __repr__(self) -> str:  # pragma: no cover
        return f"<ExternalPortfolio {self.house!r} {self.reference_month}>"
