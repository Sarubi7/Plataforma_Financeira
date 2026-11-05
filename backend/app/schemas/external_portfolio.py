"""Schemas de carteiras recomendadas externas (importação de agregadores)."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class ParsedHouseOut(BaseModel):
    house: str
    tickers: list[str]


class PreviewImportIn(BaseModel):
    url: str = Field(min_length=10, max_length=500)


class PreviewImportOut(BaseModel):
    title: str
    source_name: str
    url: str
    paragraphs_scanned: int
    houses: list[ParsedHouseOut]
    note: str = (
        "Extração automática (best-effort) de texto jornalístico público — revise antes de "
        "importar. Empresas citadas sem o ticker explícito não são capturadas."
    )


class HouseSelectionIn(BaseModel):
    house: str = Field(min_length=1, max_length=80)
    tickers: list[str] = Field(min_length=0, max_length=40)


class ImportIn(BaseModel):
    url: str = Field(min_length=10, max_length=500)
    source_name: str = Field(min_length=1, max_length=60)
    reference_month: date
    houses: list[HouseSelectionIn] = Field(min_length=1, max_length=20)


class ExternalPortfolioOut(BaseModel):
    id: int
    portfolio_id: int
    house: str
    source_name: str
    source_url: str
    reference_month: date
    fetched_at: datetime
    portfolio_name: str
    n_assets: int
