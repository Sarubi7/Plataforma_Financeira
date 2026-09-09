"""Endpoints de watchlist (MVP single-user)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import (
    Asset,
    AssetPriceHistory,
    AssetPriceLatest,
    Watchlist,
    WatchlistItem,
)
from app.schemas.watchlist import (
    WatchlistCreate,
    WatchlistItemInput,
    WatchlistItemOut,
    WatchlistListItem,
    WatchlistMovement,
    WatchlistMovementsOut,
    WatchlistOut,
)
from app.services.assets import asset_sector
from app.services.fundamentals import load_fundamentals

router = APIRouter(prefix="/watchlists", tags=["watchlist"])

_MOVE_THRESHOLD = 5.0  # % na semana para entrar em "What Changed"


def _load(db: Session, wid: int) -> Watchlist:
    wl = db.scalar(
        select(Watchlist)
        .options(selectinload(Watchlist.items).selectinload(WatchlistItem.asset))
        .where(Watchlist.id == wid)
    )
    if wl is None:
        raise HTTPException(404, "Watchlist não encontrada.")
    return wl


def _changes(db: Session, asset_ids: list[int]) -> dict[int, dict[str, float | None]]:
    """Variação semana (5 pregões) e mês (21 pregões) por ativo."""
    if not asset_ids:
        return {}
    start = date.today() - timedelta(days=60)
    rows = db.execute(
        select(AssetPriceHistory.asset_id, AssetPriceHistory.date, AssetPriceHistory.close)
        .where(AssetPriceHistory.asset_id.in_(asset_ids), AssetPriceHistory.date >= start)
        .order_by(AssetPriceHistory.date)
    ).all()
    series: dict[int, list[float]] = {}
    for aid, _d, close in rows:
        if close is not None:
            series.setdefault(aid, []).append(close)

    def _chg(closes: list[float], n: int) -> float | None:
        if len(closes) > n and closes[-1 - n]:
            return round((closes[-1] / closes[-1 - n] - 1) * 100, 2)
        return None

    return {
        aid: {"week": _chg(closes, 5), "month": _chg(closes, 21)}
        for aid, closes in series.items()
    }


def _item_out(
    item: WatchlistItem,
    latest: AssetPriceLatest | None,
    changes: dict[str, float | None],
    fund,
) -> WatchlistItemOut:
    return WatchlistItemOut(
        ticker=item.asset.ticker,
        name=item.asset.name,
        sector=asset_sector(item.asset),
        note=item.note,
        added_at=item.added_at,
        price=latest.price if latest else None,
        change_day_pct=latest.change_pct if latest else None,
        change_week_pct=changes.get("week"),
        change_month_pct=changes.get("month"),
        pl=fund.pl if fund else None,
        dividend_yield=fund.dividend_yield if fund else None,
        fundamental_score=fund.fundamental_score if fund else None,
        ref_date=latest.ref_date if latest else None,
    )


@router.get("", response_model=list[WatchlistListItem])
def list_watchlists(db: Session = Depends(get_db)) -> list[WatchlistListItem]:
    wls = db.scalars(
        select(Watchlist).options(selectinload(Watchlist.items)).order_by(Watchlist.id)
    )
    return [WatchlistListItem(id=w.id, name=w.name, n_items=len(w.items)) for w in wls]


@router.post("", response_model=WatchlistOut, status_code=201)
def create_watchlist(body: WatchlistCreate, db: Session = Depends(get_db)) -> WatchlistOut:
    wl = Watchlist(name=body.name.strip())
    db.add(wl)
    db.commit()
    return _detail(db, _load(db, wl.id))


@router.delete("/{wid}", status_code=204)
def delete_watchlist(wid: int, db: Session = Depends(get_db)) -> None:
    db.delete(_load(db, wid))
    db.commit()


@router.get("/{wid}", response_model=WatchlistOut)
def get_watchlist(wid: int, db: Session = Depends(get_db)) -> WatchlistOut:
    return _detail(db, _load(db, wid))


def _detail(db: Session, wl: Watchlist) -> WatchlistOut:
    asset_ids = [it.asset_id for it in wl.items]
    latest = {
        r.asset_id: r
        for r in db.scalars(
            select(AssetPriceLatest).where(AssetPriceLatest.asset_id.in_(asset_ids))
        )
    }
    changes = _changes(db, asset_ids)
    fund = load_fundamentals(db, asset_ids)
    items = sorted(
        (
            _item_out(
                it,
                latest.get(it.asset_id),
                changes.get(it.asset_id, {}),
                fund.get(it.asset_id),
            )
            for it in wl.items
        ),
        key=lambda x: x.ticker,
    )
    return WatchlistOut(id=wl.id, name=wl.name, n_items=len(items), items=items)


@router.put("/{wid}/items", response_model=WatchlistOut)
def add_item(wid: int, body: WatchlistItemInput, db: Session = Depends(get_db)) -> WatchlistOut:
    _load(db, wid)  # valida existência
    asset = db.scalar(select(Asset).where(Asset.ticker == body.ticker.upper()))
    if asset is None:
        raise HTTPException(400, f"Ativo {body.ticker!r} não está no universo.")
    existing = db.scalar(
        select(WatchlistItem).where(
            WatchlistItem.watchlist_id == wid, WatchlistItem.asset_id == asset.id
        )
    )
    if existing is None:
        db.add(WatchlistItem(watchlist_id=wid, asset_id=asset.id, note=body.note))
    else:
        existing.note = body.note
    db.commit()
    return _detail(db, _load(db, wid))


@router.delete("/{wid}/items/{ticker}", response_model=WatchlistOut)
def remove_item(wid: int, ticker: str, db: Session = Depends(get_db)) -> WatchlistOut:
    _load(db, wid)
    asset = db.scalar(select(Asset).where(Asset.ticker == ticker.upper()))
    item = (
        db.scalar(
            select(WatchlistItem).where(
                WatchlistItem.watchlist_id == wid, WatchlistItem.asset_id == asset.id
            )
        )
        if asset
        else None
    )
    if item is None:
        raise HTTPException(404, f"{ticker!r} não está nesta watchlist.")
    db.delete(item)
    db.commit()
    return _detail(db, _load(db, wid))


@router.get("/movements/recent", response_model=WatchlistMovementsOut)
def watchlist_movements(db: Session = Depends(get_db)) -> WatchlistMovementsOut:
    """Ativos das watchlists com movimento relevante na semana (para o Dashboard)."""
    items = db.scalars(
        select(WatchlistItem).options(
            selectinload(WatchlistItem.asset), selectinload(WatchlistItem.watchlist)
        )
    ).all()
    asset_ids = list({it.asset_id for it in items})
    changes = _changes(db, asset_ids)
    latest = {
        r.asset_id: r
        for r in db.scalars(
            select(AssetPriceLatest).where(AssetPriceLatest.asset_id.in_(asset_ids))
        )
    }
    seen: set[int] = set()
    movements: list[WatchlistMovement] = []
    for it in items:
        if it.asset_id in seen:
            continue
        wk = changes.get(it.asset_id, {}).get("week")
        if wk is not None and abs(wk) >= _MOVE_THRESHOLD:
            seen.add(it.asset_id)
            pl = latest.get(it.asset_id)
            movements.append(
                WatchlistMovement(
                    ticker=it.asset.ticker,
                    name=it.asset.name,
                    watchlist=it.watchlist.name,
                    change_week_pct=wk,
                    price=pl.price if pl else None,
                )
            )
    movements.sort(key=lambda m: -abs(m.change_week_pct))
    return WatchlistMovementsOut(threshold_pct=_MOVE_THRESHOLD, movements=movements[:8])
