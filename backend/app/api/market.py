"""Endpoints de mercado / macro."""

from __future__ import annotations

from datetime import datetime, time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import DataSource, MarketIndicator, MarketIndicatorHistory
from app.schemas.envelope import Confidence, DataEnvelope, SourceRef
from app.schemas.market import IndicatorHistoryOut, IndicatorOut, SeriesPointOut

router = APIRouter(prefix="/market", tags=["market"])


def _source_map(db: Session) -> dict[int, SourceRef]:
    out: dict[int, SourceRef] = {}
    for s in db.scalars(select(DataSource)):
        out[s.id] = SourceRef(
            name=s.name, key=s.key, official=s.official, url=s.base_url, terms_url=s.terms_url
        )
    return out


def _to_out(ind: MarketIndicator, sources: dict[int, SourceRef]) -> IndicatorOut:
    src = sources.get(ind.source_id) if ind.source_id else None
    src = src or SourceRef(name="Desconhecida", key="unknown", official=False)
    envelope: DataEnvelope[float] = DataEnvelope(
        value=ind.latest_value,
        source=src,
        as_of=(
            None if ind.latest_ref_date is None else datetime.combine(ind.latest_ref_date, time())
        ),
        fetched_at=ind.latest_fetched_at,
        confidence=Confidence.HIGH if ind.latest_value is not None else Confidence.UNAVAILABLE,
    )
    return IndicatorOut(
        code=ind.code,
        name=ind.name,
        unit=ind.unit,
        category=ind.category,
        change_pct=ind.latest_change_pct,
        data=envelope,
    )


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
    sources = _source_map(db)
    src = sources.get(ind.source_id) if ind.source_id else None
    src = src or SourceRef(name="Desconhecida", key="unknown", official=False)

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
