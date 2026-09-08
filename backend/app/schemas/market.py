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


class OverviewCardOut(IndicatorOut):
    spark: list[float] = []  # últimos N valores, para mini-gráfico


class PulseDatumOut(BaseModel):
    label: str
    value: str
    basis: str


class MarketPulseOut(BaseModel):
    data: list[PulseDatumOut]
    reading: str | None
    methodology_version: str
    rules_applied: list[str]
    as_of: date | None
    generated_from: list[str]  # indicadores usados


class MarketBoardOut(BaseModel):
    brasil: list[IndicatorOut]
    internacional: list[IndicatorOut]
    commodities: list[IndicatorOut]


class WhatChangedItemOut(BaseModel):
    code: str
    name: str
    unit: str
    latest_value: float
    previous_value: float
    latest_date: date
    previous_date: date
    change_abs: float
    change_pct: float | None
    scope: str  # "MERCADO"
