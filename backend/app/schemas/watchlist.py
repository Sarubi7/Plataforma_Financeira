"""Schemas de watchlist."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class WatchlistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class WatchlistItemInput(BaseModel):
    ticker: str
    note: str | None = Field(default=None, max_length=280)


class WatchlistItemOut(BaseModel):
    ticker: str
    name: str
    sector: str | None
    note: str | None
    added_at: datetime
    price: float | None
    change_day_pct: float | None
    change_week_pct: float | None
    change_month_pct: float | None
    pl: float | None
    dividend_yield: float | None
    fundamental_score: float | None
    ref_date: date | None


class WatchlistOut(BaseModel):
    id: int
    name: str
    n_items: int
    items: list[WatchlistItemOut]


class WatchlistListItem(BaseModel):
    id: int
    name: str
    n_items: int


class WatchlistMovement(BaseModel):
    ticker: str
    name: str
    watchlist: str
    change_week_pct: float
    price: float | None


class WatchlistMovementsOut(BaseModel):
    threshold_pct: float
    movements: list[WatchlistMovement]
