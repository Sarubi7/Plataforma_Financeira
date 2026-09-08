"""Schemas de saída para mercado / macro."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from app.schemas.envelope import DataEnvelope


class IndicatorOut(BaseModel):
    code: str
    name: str
    unit: str
    category: str
    change_pct: float | None = None
    data: DataEnvelope[float]


class SeriesPointOut(BaseModel):
    ref_date: date
    value: float


class IndicatorHistoryOut(BaseModel):
    code: str
    name: str
    unit: str
    points: list[SeriesPointOut]
    data: DataEnvelope[None]  # envelope só com fonte/timestamp da série
