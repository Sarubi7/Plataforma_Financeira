"""Screener (combinar critérios) e Comparador (2 ativos)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.assets import all_rows, build_row, source_map
from app.database import get_db
from app.models import Asset, AssetPriceLatest
from app.schemas.assets import (
    AssetRowOut,
    CompareCellOut,
    CompareOut,
    ScreenerCriterion,
    ScreenerResultOut,
)
from app.services.fundamentals import METRIC_META, load_fundamentals
from app.services.valuation import load_valuations

router = APIRouter(tags=["screener"])

_SCREENABLE = {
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
    "market_cap",
    "price",
    "change_pct",
    "margin_of_safety_pct",
}
_OPS = {
    "gt": lambda a, b: a > b,
    "gte": lambda a, b: a >= b,
    "lt": lambda a, b: a < b,
    "lte": lambda a, b: a <= b,
}


def _parse_criteria(raw: str) -> list[ScreenerCriterion]:
    out: list[ScreenerCriterion] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            metric_key, op, value = part.split(":")
            crit = ScreenerCriterion(metric=metric_key, op=op, value=float(value))
        except ValueError as exc:
            raise HTTPException(400, f"Critério inválido: {part!r} (use metrica:op:valor)") from exc
        if crit.metric not in _SCREENABLE:
            raise HTTPException(400, f"Métrica não filtrável: {crit.metric!r}")
        if crit.op not in _OPS:
            raise HTTPException(400, f"Operador inválido: {crit.op!r} (gt|gte|lt|lte)")
        out.append(crit)
    return out


@router.get("/screener", response_model=ScreenerResultOut)
def screener(
    db: Session = Depends(get_db),
    criteria: str = Query("", description="ex.: roe:gte:0.15,pl:lte:12,net_debt_ebitda:lte:2"),
    sort: str = "fundamental_score",
    order: str = "desc",
    limit: int = Query(100, ge=1, le=300),
) -> ScreenerResultOut:
    crits = _parse_criteria(criteria)
    rows = all_rows(db)
    rows = [r for r in rows if r.type in ("STOCK", "UNIT")]
    total_universe = len(rows)

    def passes(r: AssetRowOut) -> bool:
        for c in crits:
            v = getattr(r, c.metric, None)
            if v is None or not _OPS[c.op](v, c.value):
                return False
        return True

    # "com dado" = tem ao menos as métricas exigidas pelos critérios
    def has_all_data(r: AssetRowOut) -> bool:
        return all(getattr(r, c.metric, None) is not None for c in crits)

    with_data = [r for r in rows if has_all_data(r)] if crits else rows
    matched = [r for r in with_data if passes(r)]

    key = sort if sort in _SCREENABLE or sort == "ticker" else "fundamental_score"
    reverse = order.lower() == "desc"
    present = [r for r in matched if getattr(r, key, None) is not None]
    absent = [r for r in matched if getattr(r, key, None) is None]
    present.sort(key=lambda r: getattr(r, key), reverse=reverse)
    ordered = present + absent

    return ScreenerResultOut(
        total_universe=total_universe,
        with_data=len(with_data),
        matched=len(matched),
        criteria=crits,
        items=ordered[:limit],
    )


# --------------------------------------------------------------------------- #
# Comparador
# --------------------------------------------------------------------------- #
_COMPARE_ROWS: list[tuple[str, bool | None]] = [
    # (métrica, maior_é_melhor)  — None = neutro
    ("price", None),
    ("market_cap", None),
    ("pl", False),
    ("pvp", False),
    ("ev_ebitda", False),
    ("dividend_yield", True),
    ("roe", True),
    ("roic", True),
    ("gross_margin", True),
    ("net_margin", True),
    ("revenue_cagr_5y", True),
    ("net_debt_ebitda", False),
    ("current_ratio", True),
    ("fundamental_score", True),
    ("margin_of_safety_pct", True),
]


def _resolve(db: Session, ticker: str) -> Asset:
    asset = db.scalar(
        select(Asset).options(selectinload(Asset.company)).where(Asset.ticker == ticker.upper())
    )
    if asset is None:
        raise HTTPException(404, f"Ativo {ticker!r} não encontrado.")
    return asset


@router.get("/compare", response_model=CompareOut)
def compare(a: str = Query(...), b: str = Query(...), db: Session = Depends(get_db)) -> CompareOut:
    asset_a, asset_b = _resolve(db, a), _resolve(db, b)
    latest = {r.asset_id: r for r in db.scalars(select(AssetPriceLatest))}
    fund = load_fundamentals(db, [asset_a.id, asset_b.id])
    valuations = load_valuations(db, [asset_a.id, asset_b.id])
    sources = source_map(db)

    fa, fb = fund.get(asset_a.id), fund.get(asset_b.id)
    row_a = build_row(asset_a, latest.get(asset_a.id), fa, sources, valuations.get(asset_a.id))
    row_b = build_row(asset_b, latest.get(asset_b.id), fb, sources, valuations.get(asset_b.id))

    def val(row: AssetRowOut, f: object | None, key: str) -> float | None:
        v = getattr(row, key, None)
        return v if v is not None else (getattr(f, key, None) if f else None)

    rows: list[CompareCellOut] = []
    for key, higher_better in _COMPARE_ROWS:
        va, vb = val(row_a, fa, key), val(row_b, fb, key)
        better = None
        if higher_better is not None and va is not None and vb is not None and va != vb:
            better = "a" if (va > vb) == higher_better else "b"
        label, unit = METRIC_META.get(key, (key, "ratio"))
        rows.append(CompareCellOut(key=key, label=label, unit=unit, a=va, b=vb, better=better))

    return CompareOut(a=row_a, b=row_b, rows=rows)
