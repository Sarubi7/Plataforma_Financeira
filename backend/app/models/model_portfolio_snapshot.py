"""Histórico (append-only) da Carteira Quantitativa Ótima.

Cada linha é uma "foto" imutável do que o modelo recomendava numa data, com os
parâmetros e a versão da metodologia usados. Nunca é atualizada nem apagada —
serve para comparar a carteira ao longo do tempo.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import utcnow


class ModelPortfolioSnapshot(Base):
    __tablename__ = "model_portfolio_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    #: data do último pregão usado no cálculo
    as_of: Mapped[date] = mapped_column(Date, index=True)
    #: MANUAL (botão) | AUTO (após atualização de dados)
    trigger: Mapped[str] = mapped_column(String(10), default="MANUAL")

    target_count: Mapped[int] = mapped_column(Integer)
    lookback_days: Mapped[int] = mapped_column(Integer)
    n_pool: Mapped[int] = mapped_column(Integer)
    n_holdings: Mapped[int] = mapped_column(Integer)
    methodology_version: Mapped[str] = mapped_column(String(20))

    risk_free_annual_pct: Mapped[float] = mapped_column(Float)
    expected_return_pct: Mapped[float] = mapped_column(Float)
    expected_volatility_pct: Mapped[float] = mapped_column(Float)
    expected_sharpe: Mapped[float] = mapped_column(Float)
    avg_correlation: Mapped[float | None] = mapped_column(Float, default=None)

    #: ticker -> peso % (consulta/diff rápidos)
    weights: Mapped[dict] = mapped_column(JSON)
    #: resultado completo (holdings, setores, comparação, fronteira)
    payload: Mapped[dict] = mapped_column(JSON)
    #: hash do conjunto (ticker, peso) — evita gravar duplicatas idênticas
    fingerprint: Mapped[str] = mapped_column(String(64), index=True)
