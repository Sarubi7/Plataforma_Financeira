"""Schemas de saída para preços e análise técnica."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from app.schemas.envelope import SourceRef


class PriceBarOut(BaseModel):
    d: date
    o: float | None
    h: float | None
    low: float | None
    c: float | None
    ac: float | None  # adj close
    v: float | None


class PriceSeriesOut(BaseModel):
    ticker: str
    name: str
    range: str
    source: SourceRef
    as_of: date | None
    bars: list[PriceBarOut]


class TechnicalPoint(BaseModel):
    d: date
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float
    volume: float | None
    sma20: float | None = None
    sma50: float | None = None
    sma200: float | None = None
    ema20: float | None = None
    rsi: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    macd_hist: float | None = None
    bb_upper: float | None = None
    bb_mid: float | None = None
    bb_lower: float | None = None


class TechnicalReadingOut(BaseModel):
    trend: str
    rsi_value: float | None
    rsi_zone: str
    macd_state: str
    price_vs_sma: dict[int, str]
    insight: str
    rules: list[str]
    methodology_version: str


class TechnicalOut(BaseModel):
    ticker: str
    name: str
    range: str
    source: SourceRef
    as_of: date | None
    available_ranges: list[str]
    points: list[TechnicalPoint]
    reading: TechnicalReadingOut
