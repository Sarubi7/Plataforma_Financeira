"""Logs de atualização e problemas de qualidade de dados.

Alimentam a página 'Status dos Dados' e o Data Quality gate da ingestão.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import utcnow


class DataUpdateLog(Base):
    __tablename__ = "data_update_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), default=None, index=True
    )
    source_key: Mapped[str] = mapped_column(String(50), index=True)
    entity: Mapped[str] = mapped_column(String(40))  # prices | macro | fundamentals | registry
    scope: Mapped[str] = mapped_column(String(120), default="all")  # ticker/series ou 'all'

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # SUCCESS | PARTIAL | FAILED
    status: Mapped[str] = mapped_column(String(10), default="PARTIAL", index=True)
    rows_affected: Mapped[int] = mapped_column(Integer, default=0)
    error_text: Mapped[str | None] = mapped_column(String(1000), default=None)
    triggered_by: Mapped[str] = mapped_column(String(10), default="SCHEDULE")  # SCHEDULE | USER


class DataQualityIssue(Base):
    __tablename__ = "data_quality_issues"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity: Mapped[str] = mapped_column(String(40), index=True)
    entity_ref: Mapped[str] = mapped_column(String(120), index=True)
    # MISSING | DUPLICATE | INVALID_DATE | INVALID_VALUE | OUTLIER | INCONSISTENT_SERIES
    issue_type: Mapped[str] = mapped_column(String(30), index=True)
    severity: Mapped[str] = mapped_column(String(10), default="MEDIUM")  # LOW | MEDIUM | HIGH
    details: Mapped[dict | None] = mapped_column(JSON, default=None)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
