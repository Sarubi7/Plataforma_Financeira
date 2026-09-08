"""Endpoints de mercado / macro."""

from __future__ import annotations

from datetime import datetime, time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.engines.market_pulse import compute_market_pulse
from app.models import (
    Asset,
    AssetPriceLatest,
    DataSource,
    MarketIndicator,
    MarketIndicatorHistory,
)
from app.schemas.assets import (
    MarketMapNodeOut,
    MarketMapOut,
    MoverOut,
    MoversOut,
)
from app.schemas.envelope import Confidence, DataEnvelope, SourceRef
from app.schemas.market import (
    IndicatorHistoryOut,
    IndicatorOut,
    MarketBoardOut,
    MarketPulseOut,
    OverviewCardOut,
    PulseDatumOut,
    SeriesPointOut,
    WhatChangedItemOut,
)
from app.services.assets import asset_sector

router = APIRouter(prefix="/market", tags=["market"])

# Cards do bloco "Market Overview" do Dashboard.
OVERVIEW_CODES = ["IBOV", "IFIX", "USDBRL", "SELIC_META", "SP500"]
BOARD_BRASIL = ["IBOV", "IFIX", "USDBRL", "SELIC_META", "CDI_DAILY", "IPCA_12M"]
BOARD_INTERNACIONAL = ["SP500", "NASDAQ", "DOW", "VIX"]
BOARD_COMMODITIES = ["GOLD", "WTI", "BRENT"]
WHAT_CHANGED_CODES = ["IBOV", "USDBRL", "SP500", "SELIC_META"]

_UNKNOWN = SourceRef(name="Desconhecida", key="unknown", official=False)


def _source_map(db: Session) -> dict[int, SourceRef]:
    return {
        s.id: SourceRef(
            name=s.name, key=s.key, official=s.official, url=s.base_url, terms_url=s.terms_url
        )
        for s in db.scalars(select(DataSource))
    }


def _src_for(ind: MarketIndicator, sources: dict[int, SourceRef]) -> SourceRef:
    return (sources.get(ind.source_id) if ind.source_id else None) or _UNKNOWN


def _to_out(ind: MarketIndicator, sources: dict[int, SourceRef]) -> IndicatorOut:
    return IndicatorOut(
        code=ind.code,
        name=ind.name,
        unit=ind.unit,
        category=ind.category,
        change_pct=ind.latest_change_pct,
        data=DataEnvelope(
            value=ind.latest_value,
            source=_src_for(ind, sources),
            as_of=(
                None
                if ind.latest_ref_date is None
                else datetime.combine(ind.latest_ref_date, time())
            ),
            fetched_at=ind.latest_fetched_at,
            confidence=(
                Confidence.HIGH if ind.latest_value is not None else Confidence.UNAVAILABLE
            ),
        ),
    )


def _indicators_by_code(db: Session) -> dict[str, MarketIndicator]:
    return {i.code: i for i in db.scalars(select(MarketIndicator))}


def _spark(db: Session, indicator_id: int, n: int = 30) -> list[float]:
    rows = db.scalars(
        select(MarketIndicatorHistory.value)
        .where(MarketIndicatorHistory.indicator_id == indicator_id)
        .order_by(MarketIndicatorHistory.ref_date.desc())
        .limit(n)
    ).all()
    return list(reversed(rows))


def _prev_point(db: Session, indicator_id: int) -> MarketIndicatorHistory | None:
    rows = db.scalars(
        select(MarketIndicatorHistory)
        .where(MarketIndicatorHistory.indicator_id == indicator_id)
        .order_by(MarketIndicatorHistory.ref_date.desc())
        .limit(2)
    ).all()
    return rows[1] if len(rows) == 2 else None


# --------------------------------------------------------------------------- #
# Dashboard: Market Overview
# --------------------------------------------------------------------------- #
@router.get("/overview", response_model=list[OverviewCardOut])
def market_overview(db: Session = Depends(get_db)) -> list[OverviewCardOut]:
    sources = _source_map(db)
    by_code = _indicators_by_code(db)
    out: list[OverviewCardOut] = []
    for code in OVERVIEW_CODES:
        ind = by_code.get(code)
        if ind is None:
            out.append(
                OverviewCardOut(
                    code=code,
                    name=code,
                    unit="",
                    category="",
                    change_pct=None,
                    data=DataEnvelope.unavailable(_UNKNOWN, "Indicador ainda não coletado."),
                    spark=[],
                )
            )
            continue
        base = _to_out(ind, sources)
        out.append(OverviewCardOut(**base.model_dump(), spark=_spark(db, ind.id)))
    return out


# --------------------------------------------------------------------------- #
# Dashboard: Market Pulse (dados x leitura, separados)
# --------------------------------------------------------------------------- #
@router.get("/pulse", response_model=MarketPulseOut)
def market_pulse(db: Session = Depends(get_db)) -> MarketPulseOut:
    by_code = _indicators_by_code(db)
    ibov = by_code.get("IBOV")
    usd = by_code.get("USDBRL")
    vix = by_code.get("VIX")

    pulse = compute_market_pulse(
        ibov_change_pct=ibov.latest_change_pct if ibov else None,
        usdbrl_change_pct=usd.latest_change_pct if usd else None,
        vix_level=vix.latest_value if vix else None,
    )
    as_of = ibov.latest_ref_date if ibov else None
    used = [c for c, i in (("IBOV", ibov), ("USDBRL", usd), ("VIX", vix)) if i is not None]
    return MarketPulseOut(
        data=[PulseDatumOut(label=d.label, value=d.value, basis=d.basis) for d in pulse.data],
        reading=pulse.reading,
        methodology_version=pulse.methodology_version,
        rules_applied=pulse.rules_applied,
        as_of=as_of,
        generated_from=used,
    )


# --------------------------------------------------------------------------- #
# Página Mercado: quadro agrupado
# --------------------------------------------------------------------------- #
@router.get("/board", response_model=MarketBoardOut)
def market_board(db: Session = Depends(get_db)) -> MarketBoardOut:
    sources = _source_map(db)
    by_code = _indicators_by_code(db)

    def group(codes: list[str]) -> list[IndicatorOut]:
        result = []
        for code in codes:
            ind = by_code.get(code)
            if ind is None:
                result.append(
                    IndicatorOut(
                        code=code,
                        name=code,
                        unit="",
                        category="",
                        change_pct=None,
                        data=DataEnvelope.unavailable(_UNKNOWN, "Indicador ainda não coletado."),
                    )
                )
            else:
                result.append(_to_out(ind, sources))
        return result

    return MarketBoardOut(
        brasil=group(BOARD_BRASIL),
        internacional=group(BOARD_INTERNACIONAL),
        commodities=group(BOARD_COMMODITIES),
    )


# --------------------------------------------------------------------------- #
# Dashboard: What Changed (hoje vs. pregão anterior)
# --------------------------------------------------------------------------- #
@router.get("/what-changed", response_model=list[WhatChangedItemOut])
def what_changed(db: Session = Depends(get_db)) -> list[WhatChangedItemOut]:
    by_code = _indicators_by_code(db)
    out: list[WhatChangedItemOut] = []
    for code in WHAT_CHANGED_CODES:
        ind = by_code.get(code)
        if ind is None or ind.latest_value is None or ind.latest_ref_date is None:
            continue
        prev = _prev_point(db, ind.id)
        if prev is None:
            continue
        change_abs = ind.latest_value - prev.value
        if abs(change_abs) < 1e-9:  # "What Changed" só lista o que mudou
            continue
        change_pct = (ind.latest_value / prev.value - 1) * 100 if prev.value else None
        out.append(
            WhatChangedItemOut(
                code=ind.code,
                name=ind.name,
                unit=ind.unit,
                latest_value=ind.latest_value,
                previous_value=prev.value,
                latest_date=ind.latest_ref_date,
                previous_date=prev.ref_date,
                change_abs=change_abs,
                change_pct=change_pct,
                scope="MERCADO",
            )
        )
    return out


# --------------------------------------------------------------------------- #
# Dashboard: Principais Movimentos
# --------------------------------------------------------------------------- #
def _priced_assets(db: Session) -> list[tuple[Asset, AssetPriceLatest]]:
    latest = {r.asset_id: r for r in db.scalars(select(AssetPriceLatest))}
    out = []
    for a in db.scalars(
        select(Asset).options(selectinload(Asset.company)).where(Asset.is_active.is_(True))
    ):
        r = latest.get(a.id)
        if r is not None and r.price is not None:
            out.append((a, r))
    return out


def _mover(a: Asset, r: AssetPriceLatest) -> MoverOut:
    return MoverOut(
        ticker=a.ticker,
        name=a.name,
        sector=asset_sector(a),
        price=r.price,
        change_pct=r.change_pct,
        volume=r.volume,
        ref_date=r.ref_date,
    )


@router.get("/movers", response_model=MoversOut)
def market_movers(
    period: str = "1d", limit: int = 5, db: Session = Depends(get_db)
) -> MoversOut:
    limit = max(1, min(limit, 20))
    priced = _priced_assets(db)
    as_of = max((r.ref_date for _, r in priced), default=None)

    with_change = [(a, r) for a, r in priced if r.change_pct is not None]
    by_change = sorted(with_change, key=lambda x: x[1].change_pct, reverse=True)
    with_vol = [(a, r) for a, r in priced if r.volume]
    by_vol = sorted(with_vol, key=lambda x: x[1].volume, reverse=True)

    return MoversOut(
        period=period,
        as_of=as_of,
        gainers=[_mover(a, r) for a, r in by_change[:limit]],
        losers=[_mover(a, r) for a, r in list(reversed(by_change))[:limit]],
        most_active=[_mover(a, r) for a, r in by_vol[:limit]],
    )


# --------------------------------------------------------------------------- #
# Dashboard: Market Map (heatmap)
# --------------------------------------------------------------------------- #
@router.get("/map", response_model=MarketMapOut)
def market_map(period: str = "1d", db: Session = Depends(get_db)) -> MarketMapOut:
    priced = _priced_assets(db)
    as_of = max((r.ref_date for _, r in priced), default=None)
    nodes = [
        MarketMapNodeOut(
            ticker=a.ticker,
            name=a.name,
            sector=asset_sector(a),
            market_cap=r.market_cap,
            change_pct=r.change_pct,
            price=r.price,
        )
        for a, r in priced
        if a.type in ("STOCK", "UNIT")
    ]
    return MarketMapOut(
        period=period,
        as_of=as_of,
        has_market_cap=any(n.market_cap for n in nodes),
        nodes=nodes,
    )


# --------------------------------------------------------------------------- #
# Indicadores (genérico)
# --------------------------------------------------------------------------- #
@router.get("/indicators", response_model=list[IndicatorOut])
def list_indicators(db: Session = Depends(get_db)) -> list[IndicatorOut]:
    sources = _source_map(db)
    rows = db.scalars(
        select(MarketIndicator).order_by(MarketIndicator.category, MarketIndicator.code)
    )
    return [_to_out(r, sources) for r in rows]


@router.get("/indicators/{code}", response_model=IndicatorOut)
def get_indicator(code: str, db: Session = Depends(get_db)) -> IndicatorOut:
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == code.upper()))
    if ind is None:
        raise HTTPException(404, f"Indicador {code!r} não encontrado.")
    return _to_out(ind, _source_map(db))


@router.get("/indicators/{code}/history", response_model=IndicatorHistoryOut)
def get_indicator_history(
    code: str, limit: int = 2000, db: Session = Depends(get_db)
) -> IndicatorHistoryOut:
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == code.upper()))
    if ind is None:
        raise HTTPException(404, f"Indicador {code!r} não encontrado.")

    limit = max(1, min(limit, 20000))
    hist = list(
        db.scalars(
            select(MarketIndicatorHistory)
            .where(MarketIndicatorHistory.indicator_id == ind.id)
            .order_by(MarketIndicatorHistory.ref_date.desc())
            .limit(limit)
        )
    )
    hist.reverse()
    src = _src_for(ind, _source_map(db))

    return IndicatorHistoryOut(
        code=ind.code,
        name=ind.name,
        unit=ind.unit,
        points=[SeriesPointOut(ref_date=h.ref_date, value=h.value) for h in hist],
        data=DataEnvelope(
            value=None,
            source=src,
            as_of=None,
            fetched_at=ind.latest_fetched_at,
            confidence=Confidence.HIGH if hist else Confidence.UNAVAILABLE,
        ),
    )
