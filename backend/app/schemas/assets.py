"""Schemas de saída para ativos."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel

from app.schemas.envelope import SourceRef


class AssetRowOut(BaseModel):
    ticker: str
    name: str
    type: str
    sector: str | None
    universe_tier: int

    price: float | None = None
    change_pct: float | None = None
    volume: float | None = None
    market_cap: float | None = None
    week52_high: float | None = None
    week52_low: float | None = None

    ref_date: date | None = None
    fetched_at: datetime | None = None
    source: SourceRef | None = None
    stale: bool = False


class AssetListOut(BaseModel):
    total: int
    count: int
    items: list[AssetRowOut]


class MoverOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    price: float | None
    change_pct: float | None
    volume: float | None
    ref_date: date | None


class MoversOut(BaseModel):
    period: str
    as_of: date | None
    gainers: list[MoverOut]
    losers: list[MoverOut]
    most_active: list[MoverOut]


class MarketMapNodeOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    market_cap: float | None
    change_pct: float | None
    price: float | None


class MarketMapOut(BaseModel):
    period: str
    as_of: date | None
    has_market_cap: bool
    nodes: list[MarketMapNodeOut]
