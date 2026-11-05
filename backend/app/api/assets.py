"""Endpoints do universo de ativos (lista + detalhe rápido)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Asset, AssetPriceLatest, CompanyFundamentals, CompanyValuation, DataSource
from app.schemas.assets import AssetListOut, AssetRowOut
from app.schemas.envelope import SourceRef
from app.services.assets import asset_sector
from app.services.fundamentals import load_fundamentals
from app.services.valuation import load_valuations

router = APIRouter(prefix="/assets", tags=["assets"])

_SORTABLE = {
    "ticker",
    "price",
    "change_pct",
    "volume",
    "market_cap",
    "universe_tier",
    "pl",
    "pvp",
    "ev_ebitda",
    "dividend_yield",
    "roe",
    "roic",
    "net_margin",
    "net_debt_ebitda",
    "revenue_cagr_5y",
    "fundamental_score",
    "margin_of_safety_pct",
}


def source_map(db: Session) -> dict[int, SourceRef]:
    return {
        s.id: SourceRef(
            name=s.name, key=s.key, official=s.official, url=s.base_url, terms_url=s.terms_url
        )
        for s in db.scalars(select(DataSource))
    }


def build_row(
    asset: Asset,
    latest: AssetPriceLatest | None,
    fund: CompanyFundamentals | None,
    sources: dict[int, SourceRef],
    valuation: CompanyValuation | None = None,
) -> AssetRowOut:
    price_src = sources.get(latest.source_id) if latest and latest.source_id else None
    return AssetRowOut(
        ticker=asset.ticker,
        name=asset.name,
        type=asset.type,
        sector=asset_sector(asset),
        universe_tier=asset.universe_tier,
        price=latest.price if latest else None,
        change_pct=latest.change_pct if latest else None,
        volume=latest.volume if latest else None,
        market_cap=(latest.market_cap if latest else None) or (fund.market_cap if fund else None),
        week52_high=latest.week52_high if latest else None,
        week52_low=latest.week52_low if latest else None,
        ref_date=latest.ref_date if latest else None,
        fetched_at=latest.fetched_at if latest else None,
        source=price_src,
        stale=latest.stale if latest else False,
        pl=fund.pl if fund else None,
        pvp=fund.pvp if fund else None,
        ev_ebitda=fund.ev_ebitda if fund else None,
        dividend_yield=fund.dividend_yield if fund else None,
        roe=fund.roe if fund else None,
        roic=fund.roic if fund else None,
        net_margin=fund.net_margin if fund else None,
        net_debt_ebitda=fund.net_debt_ebitda if fund else None,
        revenue_cagr_5y=fund.revenue_cagr_5y if fund else None,
        fundamental_score=fund.fundamental_score if fund else None,
        fundamentals_source=fund.source_key if fund else None,
        fundamentals_as_of=fund.ref_date if fund else None,
        consolidated_fair_value=valuation.consolidated_fair_value if valuation else None,
        margin_of_safety_pct=valuation.margin_of_safety_pct if valuation else None,
        margin_of_safety_band=valuation.margin_of_safety_band if valuation else None,
    )


def all_rows(db: Session) -> list[AssetRowOut]:
    assets = list(
        db.scalars(
            select(Asset).options(selectinload(Asset.company)).where(Asset.is_active.is_(True))
        )
    )
    latest = {r.asset_id: r for r in db.scalars(select(AssetPriceLatest))}
    fund = load_fundamentals(db, [a.id for a in assets])
    valuations = load_valuations(db, [a.id for a in assets])
    sources = source_map(db)
    return [
        build_row(a, latest.get(a.id), fund.get(a.id), sources, valuations.get(a.id))
        for a in assets
    ]


@router.get("", response_model=AssetListOut)
def list_assets(
    db: Session = Depends(get_db),
    q: str | None = None,
    type: str | None = None,  # noqa: A002 — nome de domínio
    sector: str | None = None,
    tier: int | None = None,
    sort: str = "ticker",
    order: str = "asc",
    limit: int = Query(300, ge=1, le=1200),
    offset: int = Query(0, ge=0),
) -> AssetListOut:
    rows = all_rows(db)

    if q:
        needle = q.lower()
        rows = [r for r in rows if needle in r.ticker.lower() or needle in r.name.lower()]
    if type:
        rows = [r for r in rows if r.type == type.upper()]
    if sector:
        rows = [r for r in rows if (r.sector or "").lower() == sector.lower()]
    if tier is not None:
        rows = [r for r in rows if r.universe_tier == tier]

    if sort not in _SORTABLE:
        raise HTTPException(400, f"sort inválido; use um de {sorted(_SORTABLE)}")
    reverse = order.lower() == "desc"
    present = [r for r in rows if getattr(r, sort) is not None]
    absent = [r for r in rows if getattr(r, sort) is None]
    present.sort(key=lambda r: getattr(r, sort), reverse=reverse)
    rows = present + absent  # ativos sem o dado ficam sempre no fim

    total = len(rows)
    page = rows[offset : offset + limit]
    return AssetListOut(total=total, count=len(page), items=page)


@router.get("/{ticker}", response_model=AssetRowOut)
def get_asset(ticker: str, db: Session = Depends(get_db)) -> AssetRowOut:
    asset = db.scalar(
        select(Asset).options(selectinload(Asset.company)).where(Asset.ticker == ticker.upper())
    )
    if asset is None:
        raise HTTPException(404, f"Ativo {ticker!r} não encontrado.")
    latest = db.get(AssetPriceLatest, asset.id)
    fund = load_fundamentals(db, [asset.id]).get(asset.id)
    valuation = load_valuations(db, [asset.id]).get(asset.id)
    return build_row(asset, latest, fund, source_map(db), valuation)
