"""Portfolio Engine — valor, composição e performance da carteira.

Metodologia (docs/01-metodologia.md §2):
- Valor da carteira = Σ (quantidade_i × preço_i)
- Resultado da posição = quantidade × (preço_atual − preço_médio)
- Peso = valor_posição / valor_total
- Performance: série HIPOTÉTICA — mantém as posições atuais ao longo da janela
  (ignora aportes/retiradas; TWR com fluxo de caixa fica para V1.1)
- Benchmarks: IBOV (nível do índice) e CDI (acúmulo geométrico do fator diário)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Asset,
    AssetPriceHistory,
    AssetPriceLatest,
    MarketIndicator,
    MarketIndicatorHistory,
    Portfolio,
)
from app.services.assets import asset_sector

_PERIOD_DAYS = {"1M": 21, "3M": 63, "6M": 126, "1Y": 252, "2Y": 504, "YTD": None, "MAX": None}


@dataclass(slots=True)
class PositionValue:
    ticker: str
    name: str
    sector: str | None
    quantity: float
    avg_price: float | None
    price: float | None
    ref_date: date | None
    value: float | None
    cost: float | None
    result_abs: float | None
    result_pct: float | None
    weight: float | None


@dataclass(slots=True)
class PortfolioSummary:
    total_value: float
    total_cost: float | None
    result_abs: float | None
    result_pct: float | None
    n_assets: int
    n_priced: int
    as_of: date | None
    positions: list[PositionValue] = field(default_factory=list)


def _latest_prices(db: Session, asset_ids: list[int]) -> dict[int, AssetPriceLatest]:
    if not asset_ids:
        return {}
    return {
        r.asset_id: r
        for r in db.scalars(
            select(AssetPriceLatest).where(AssetPriceLatest.asset_id.in_(asset_ids))
        )
    }


def compute_summary(db: Session, portfolio: Portfolio) -> PortfolioSummary:
    positions = list(portfolio.positions)
    asset_ids = [p.asset_id for p in positions]
    latest = _latest_prices(db, asset_ids)
    assets = {
        a.id: a
        for a in db.scalars(
            select(Asset).options(selectinload(Asset.company)).where(Asset.id.in_(asset_ids))
        )
    }

    rows: list[PositionValue] = []
    total_value = 0.0
    total_cost = 0.0
    has_cost = True
    n_priced = 0
    as_of: date | None = None

    for pos in positions:
        asset = assets.get(pos.asset_id)
        pl = latest.get(pos.asset_id)
        price = pl.price if pl else None
        if pl and pl.ref_date and (as_of is None or pl.ref_date > as_of):
            as_of = pl.ref_date
        value = price * pos.quantity if price is not None else None
        cost = pos.avg_price * pos.quantity if pos.avg_price is not None else None
        if value is not None:
            total_value += value
            n_priced += 1
        if cost is not None:
            total_cost += cost
        else:
            has_cost = False
        result_abs = (value - cost) if (value is not None and cost is not None) else None
        result_pct = (
            (price / pos.avg_price - 1) * 100
            if (price is not None and pos.avg_price)
            else None
        )
        rows.append(
            PositionValue(
                ticker=asset.ticker if asset else str(pos.asset_id),
                name=asset.name if asset else "",
                sector=asset_sector(asset) if asset else None,
                quantity=pos.quantity,
                avg_price=pos.avg_price,
                price=price,
                ref_date=pl.ref_date if pl else None,
                value=value,
                cost=cost,
                result_abs=result_abs,
                result_pct=result_pct,
                weight=None,
            )
        )

    for r in rows:
        r.weight = (r.value / total_value * 100) if (r.value and total_value) else None

    result_abs = (total_value - total_cost) if has_cost and total_value else None
    result_pct = (
        (total_value / total_cost - 1) * 100 if (has_cost and total_cost) else None
    )
    rows.sort(key=lambda r: (r.value is None, -(r.value or 0)))
    return PortfolioSummary(
        total_value=round(total_value, 2),
        total_cost=round(total_cost, 2) if has_cost else None,
        result_abs=round(result_abs, 2) if result_abs is not None else None,
        result_pct=round(result_pct, 2) if result_pct is not None else None,
        n_assets=len(positions),
        n_priced=n_priced,
        as_of=as_of,
        positions=rows,
    )


def compute_composition(summary: PortfolioSummary) -> dict:
    by_asset = [
        {"label": p.ticker, "value": round(p.value, 2), "weight": round(p.weight, 2)}
        for p in summary.positions
        if p.value and p.weight
    ]
    sectors: dict[str, float] = {}
    for p in summary.positions:
        if p.value:
            sectors[p.sector or "Sem setor"] = sectors.get(p.sector or "Sem setor", 0.0) + p.value
    total = sum(sectors.values()) or 1.0
    by_sector = sorted(
        (
            {"label": s, "value": round(v, 2), "weight": round(v / total * 100, 2)}
            for s, v in sectors.items()
        ),
        key=lambda x: -x["value"],
    )
    return {"by_asset": by_asset, "by_sector": by_sector}


def _price_frame(db: Session, asset_ids: list[int], start: date) -> pd.DataFrame:
    rows = db.execute(
        select(AssetPriceHistory.asset_id, AssetPriceHistory.date, AssetPriceHistory.adj_close)
        .where(AssetPriceHistory.asset_id.in_(asset_ids), AssetPriceHistory.date >= start)
        .order_by(AssetPriceHistory.date)
    ).all()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows, columns=["asset_id", "date", "adj_close"])
    wide = df.pivot_table(index="date", columns="asset_id", values="adj_close")
    return wide.sort_index().ffill().dropna()


def _indicator_series(db: Session, code: str, start: date) -> pd.Series:
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == code))
    if ind is None:
        return pd.Series(dtype="float64")
    rows = db.execute(
        select(MarketIndicatorHistory.ref_date, MarketIndicatorHistory.value)
        .where(
            MarketIndicatorHistory.indicator_id == ind.id,
            MarketIndicatorHistory.ref_date >= start,
        )
        .order_by(MarketIndicatorHistory.ref_date)
    ).all()
    return pd.Series({r[0]: r[1] for r in rows}, dtype="float64")


def compute_performance(db: Session, portfolio: Portfolio, period: str = "1Y") -> dict:
    positions = portfolio.positions
    if not positions:
        return {"period": period, "points": [], "note": "Carteira vazia."}

    days = _PERIOD_DAYS.get(period.upper(), 252)
    today = date.today()
    start = date(today.year, 1, 1) if period.upper() == "YTD" else (
        today - timedelta(days=int((days or 3650) * 1.6))
    )

    qty = {p.asset_id: p.quantity for p in positions}
    prices = _price_frame(db, list(qty), start)
    if prices.empty or len(prices) < 2:
        return {"period": period, "points": [], "note": "Histórico de preços insuficiente."}

    # janela final
    if days is not None and period.upper() != "YTD":
        prices = prices.iloc[-days:]
    elif period.upper() == "YTD":
        prices = prices[prices.index >= start]

    value = pd.Series(0.0, index=prices.index)
    for aid, q in qty.items():
        if aid in prices.columns:
            value = value + prices[aid] * q
    idx_dates = [d.date() if hasattr(d, "date") else d for d in prices.index]
    port = (value / (value.iloc[0] or 1.0) * 100).round(2).tolist()

    ibov = _indicator_series(db, "IBOV", idx_dates[0])
    ibov_rebased = _rebase_to_dates(ibov, idx_dates)

    cdi_daily = _indicator_series(db, "CDI_DAILY", idx_dates[0] - timedelta(days=5))
    cdi_rebased = _cdi_rebased(cdi_daily, idx_dates)

    points = []
    for i, d in enumerate(idx_dates):
        pt: dict = {"date": d.isoformat(), "portfolio": port[i]}
        if ibov_rebased and ibov_rebased[i] is not None:
            pt["ibov"] = ibov_rebased[i]
        if cdi_rebased and cdi_rebased[i] is not None:
            pt["cdi"] = cdi_rebased[i]
        points.append(pt)

    return {
        "period": period,
        "start": idx_dates[0].isoformat(),
        "points": points,
        "methodology": "Retorno ponderado por valor das posições atuais, base 100. "
        "Ignora aportes/retiradas no período.",
    }


def _last_at_or_before(series: pd.Series, d: date) -> float | None:
    if series.empty:
        return None
    prior = series[series.index <= d]
    return float(prior.iloc[-1]) if len(prior) else None


def _rebase_to_dates(series: pd.Series, dates: list[date]) -> list[float | None] | None:
    if series.empty:
        return None
    base = _last_at_or_before(series, dates[0])
    if not base:
        return None
    return [
        round(v / base * 100, 2) if (v := _last_at_or_before(series, d)) is not None else None
        for d in dates
    ]


def _cdi_rebased(cdi_daily_pct: pd.Series, dates: list[date]) -> list[float | None] | None:
    """CDI base 100 na primeira data: acúmulo geométrico do fator diário."""
    if cdi_daily_pct.empty:
        return None
    cum = 1.0
    factor: dict[date, float] = {}
    for d in sorted(cdi_daily_pct.index):
        if d < dates[0]:
            continue
        factor[d] = cum  # valor ANTES do rendimento do dia
        cum *= 1 + cdi_daily_pct[d] / 100.0
    if not factor:
        return None
    base = next(iter(factor.values()))
    return [
        round(v / base * 100, 2)
        if (v := max((factor[k] for k in factor if k <= d), default=None)) is not None
        else None
        for d in dates
    ]
