"""Endpoints do universo de ativos."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Asset, AssetPriceLatest, DataSource
from app.schemas.assets import AssetListOut, AssetRowOut
from app.schemas.envelope import SourceRef
from app.services.assets import asset_sector

router = APIRouter(prefix="/assets", tags=["assets"])

_SORTABLE = {"ticker", "price", "change_pct", "volume", "market_cap", "universe_tier"}


def _source_map(db: Session) -> dict[int, SourceRef]:
    return {
        s.id: SourceRef(
            name=s.name, key=s.key, official=s.official, url=s.base_url, terms_url=s.terms_url
        )
        for s in db.scalars(select(DataSource))
    }


def _row(
    asset: Asset, latest: AssetPriceLatest | None, sources: dict[int, SourceRef]
) -> AssetRowOut:
    src = None
    if latest and latest.source_id:
        src = sources.get(latest.source_id)
    return AssetRowOut(
        ticker=asset.ticker,
        name=asset.name,
        type=asset.type,
        sector=asset_sector(asset),
        universe_tier=asset.universe_tier,
        price=latest.price if latest else None,
        change_pct=latest.change_pct if latest else None,
        volume=latest.volume if latest else None,
        market_cap=latest.market_cap if latest else None,
        week52_high=latest.week52_high if latest else None,
        week52_low=latest.week52_low if latest else None,
        ref_date=latest.ref_date if latest else None,
        fetched_at=latest.fetched_at if latest else None,
        source=src,
        stale=latest.stale if latest else False,
    )


@router.get("", response_model=AssetListOut)
def list_assets(
    db: Session = Depends(get_db),
    q: str | None = None,
    type: str | None = None,  # noqa: A002 — nome de domínio
    sector: str | None = None,
    tier: int | None = None,
    sort: str = "ticker",
    order: str = "asc",
    limit: int = Query(300, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> AssetListOut:
    assets = list(
        db.scalars(select(Asset).options(selectinload(Asset.company)).where(Asset.is_active.is_(True)))
    )
    latest = {r.asset_id: r for r in db.scalars(select(AssetPriceLatest))}
    sources = _source_map(db)

    rows = [_row(a, latest.get(a.id), sources) for a in assets]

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
    return _row(asset, latest, _source_map(db))
