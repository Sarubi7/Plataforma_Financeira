"""Endpoints de preço histórico e análise técnica."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.engines.technical import compute_reading, compute_series
from app.models import Asset, AssetPriceHistory, AssetPriceLatest
from app.schemas.envelope import SourceRef
from app.schemas.technical import (
    PriceBarOut,
    PriceSeriesOut,
    TechnicalOut,
    TechnicalPoint,
    TechnicalReadingOut,
)
from app.services.data_sources import source_ref

router = APIRouter(prefix="/assets", tags=["technical"])

_RANGES: dict[str, int | None] = {
    "1M": 21, "3M": 63, "6M": 126, "1Y": 252, "5Y": 1260, "MAX": None,
}


def _resolve(db: Session, ticker: str) -> Asset:
    asset = db.scalar(select(Asset).where(Asset.ticker == ticker.upper()))
    if asset is None:
        raise HTTPException(404, f"Ativo {ticker!r} não encontrado.")
    return asset


def _history(db: Session, asset_id: int) -> list[AssetPriceHistory]:
    return list(
        db.scalars(
            select(AssetPriceHistory)
            .where(AssetPriceHistory.asset_id == asset_id)
            .order_by(AssetPriceHistory.date)
        )
    )


def _available_ranges(n_bars: int) -> list[str]:
    return [r for r, d in _RANGES.items() if d is None or n_bars >= min(d, 15)]


def _src(asset: Asset, db: Session) -> SourceRef:
    latest = db.get(AssetPriceLatest, asset.id)
    return source_ref(latest.source_key if latest and latest.source_key else "yahoo_finance")


@router.get("/{ticker}/prices", response_model=PriceSeriesOut)
def asset_prices(
    ticker: str, period: str = Query("1Y"), db: Session = Depends(get_db)
) -> PriceSeriesOut:
    asset = _resolve(db, ticker)
    hist = _history(db, asset.id)
    if not hist:
        raise HTTPException(404, "Sem histórico de preços para este ativo.")
    window = _RANGES.get(period.upper(), 252)
    view = hist if window is None else hist[-window:]
    return PriceSeriesOut(
        ticker=asset.ticker,
        name=asset.name,
        range=period.upper(),
        source=_src(asset, db),
        as_of=hist[-1].date,
        bars=[
            PriceBarOut(
                d=b.date, o=b.open, h=b.high, low=b.low, c=b.close, ac=b.adj_close, v=b.volume
            )
            for b in view
        ],
    )


@router.get("/{ticker}/technical", response_model=TechnicalOut)
def asset_technical(
    ticker: str, period: str = Query("1Y"), db: Session = Depends(get_db)
) -> TechnicalOut:
    asset = _resolve(db, ticker)
    hist = _history(db, asset.id)
    if len(hist) < 30:
        raise HTTPException(404, "Histórico insuficiente para análise técnica (mín. 30 pregões).")

    dates = [b.date for b in hist]
    closes = [float(b.adj_close if b.adj_close is not None else b.close or 0.0) for b in hist]
    volumes = [b.volume for b in hist]

    series = compute_series(dates, closes, volumes)
    reading = compute_reading(series)

    window = _RANGES.get(period.upper(), 252)
    idx0 = 0 if window is None else max(0, len(hist) - window)

    def _adj(i: int, field: float | None) -> float | None:
        # OHLC ajustado pelo mesmo fator do Adj Close, para casar com as médias
        b = hist[i]
        if field is None or not b.close:
            return field
        return round(field * (closes[i] / b.close), 4)

    points = [
        TechnicalPoint(
            d=series.dates[i],
            open=_adj(i, hist[i].open),
            high=_adj(i, hist[i].high),
            low=_adj(i, hist[i].low),
            close=series.close[i],
            volume=series.volume[i],
            sma20=series.sma[20][i],
            sma50=series.sma[50][i],
            sma200=series.sma[200][i],
            ema20=series.ema[20][i],
            rsi=series.rsi[i],
            macd=series.macd[i],
            macd_signal=series.macd_signal[i],
            macd_hist=series.macd_hist[i],
            bb_upper=series.bb_upper[i],
            bb_mid=series.bb_mid[i],
            bb_lower=series.bb_lower[i],
        )
        for i in range(idx0, len(hist))
    ]

    return TechnicalOut(
        ticker=asset.ticker,
        name=asset.name,
        range=period.upper(),
        source=_src(asset, db),
        as_of=dates[-1],
        available_ranges=_available_ranges(len(hist)),
        points=points,
        reading=TechnicalReadingOut(
            trend=reading.trend,
            rsi_value=reading.rsi_value,
            rsi_zone=reading.rsi_zone,
            macd_state=reading.macd_state,
            price_vs_sma=reading.price_vs_sma,
            insight=reading.insight,
            rules=reading.rules,
            methodology_version=reading.methodology_version,
        ),
    )
