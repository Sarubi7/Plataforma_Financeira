"""RiskEngine — risco da carteira. Fórmulas: docs/01-metodologia.md §4–10, §15.

Tudo com base em retornos diários (Adj Close). Sempre exibir janela, taxa livre de
risco e metodologia. Quando não há histórico suficiente, dizê-lo — nunca estimar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import METHODOLOGY_VERSION
from app.models import (
    Asset,
    AssetPriceHistory,
    MarketIndicator,
    MarketIndicatorHistory,
    Portfolio,
)
from app.services.assets import asset_sector

TRADING_DAYS = 252
_MIN_OVERLAP = 63
_CONC_TOP3 = 40.0
_CONC_HHI = 0.18
_CONC_SECTOR = 40.0
_HIGH_CORR = 0.7


@dataclass(slots=True)
class RiskAlert:
    severity: str  # HIGH | MEDIUM | LOW
    title: str
    detail: str


@dataclass(slots=True)
class RiskSummary:
    window_days: int
    as_of: date | None
    n_assets: int
    n_analyzed: int
    data_sufficient: bool
    methodology_version: str = METHODOLOGY_VERSION
    note: str | None = None

    volatility_annual_pct: float | None = None
    return_annual_pct: float | None = None
    risk_free_annual_pct: float | None = None
    risk_free_label: str = "CDI"
    sharpe: float | None = None
    beta: float | None = None

    max_drawdown_pct: float | None = None
    drawdown_peak: date | None = None
    drawdown_trough: date | None = None
    drawdown_recovered: bool = False
    underwater: list[dict] = field(default_factory=list)

    concentration: dict = field(default_factory=dict)
    correlation: dict = field(default_factory=dict)
    diversification: dict = field(default_factory=dict)
    risk_score: dict = field(default_factory=dict)
    contributions: list[dict] = field(default_factory=list)
    alerts: list[RiskAlert] = field(default_factory=list)


def _returns_frame(db: Session, asset_ids: list[int], start: date) -> pd.DataFrame:
    rows = db.execute(
        select(AssetPriceHistory.asset_id, AssetPriceHistory.date, AssetPriceHistory.adj_close)
        .where(AssetPriceHistory.asset_id.in_(asset_ids), AssetPriceHistory.date >= start)
        .order_by(AssetPriceHistory.date)
    ).all()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows, columns=["asset_id", "date", "adj_close"])
    wide = df.pivot_table(index="date", columns="asset_id", values="adj_close").sort_index()
    return wide.pct_change().dropna(how="all")


def _rf_annual(db: Session, start: date, n_days: int) -> tuple[float | None, str]:
    """CDI acumulado no período, anualizado."""
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == "CDI_DAILY"))
    if ind is None:
        return None, "CDI"
    rows = db.execute(
        select(MarketIndicatorHistory.value)
        .where(
            MarketIndicatorHistory.indicator_id == ind.id,
            MarketIndicatorHistory.ref_date >= start,
        )
        .order_by(MarketIndicatorHistory.ref_date)
    ).all()
    if not rows:
        return None, "CDI"
    factor = np.prod([1 + r[0] / 100.0 for r in rows])
    period_return = factor - 1
    ann = (1 + period_return) ** (TRADING_DAYS / max(len(rows), 1)) - 1
    return round(ann * 100, 2), "CDI"


def _ibov_returns(db: Session, start: date) -> pd.Series:
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == "IBOV"))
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
    s = pd.Series({r[0]: r[1] for r in rows}, dtype="float64").sort_index()
    return s.pct_change().dropna()


def _drawdown(value: pd.Series) -> tuple[float, date | None, date | None, bool, list[dict]]:
    peak = value.cummax()
    dd = value / peak - 1
    trough_idx = dd.idxmin()
    max_dd = float(dd.min())
    peak_idx = value.loc[:trough_idx].idxmax() if trough_idx is not None else None
    recovered = (
        bool((value.loc[trough_idx:] >= peak.loc[trough_idx]).any()) if trough_idx else False
    )
    step = max(1, len(dd) // 180)
    underwater = [
        {
            "date": (d.date() if hasattr(d, "date") else d).isoformat(),
            "dd": round(float(v) * 100, 2),
        }
        for d, v in dd.iloc[::step].items()
    ]
    return (
        round(max_dd * 100, 2),
        peak_idx.date() if hasattr(peak_idx, "date") else peak_idx,
        trough_idx.date() if hasattr(trough_idx, "date") else trough_idx,
        recovered,
        underwater,
    )


def compute_risk(
    db: Session, portfolio: Portfolio, window_days: int = TRADING_DAYS
) -> RiskSummary:
    positions = list(portfolio.positions)
    n_assets = len(positions)
    if n_assets == 0:
        return RiskSummary(
            window_days=window_days, as_of=None, n_assets=0, n_analyzed=0,
            data_sufficient=False, note="Carteira vazia.",
        )

    asset_ids = [p.asset_id for p in positions]
    assets = {
        a.id: a
        for a in db.scalars(
            select(Asset).where(Asset.id.in_(asset_ids))
        )
    }
    start = date.today() - timedelta(days=int(window_days * 2.2) + 40)
    rets = _returns_frame(db, asset_ids, start)
    if rets.empty or len(rets) < _MIN_OVERLAP:
        return RiskSummary(
            window_days=window_days, as_of=None, n_assets=n_assets, n_analyzed=0,
            data_sufficient=False,
            note=f"Histórico insuficiente: são necessários ≥ {_MIN_OVERLAP} pregões "
            "com preço para todos os ativos.",
        )

    rets = rets.tail(window_days)
    analyzed = [
        aid
        for aid in asset_ids
        if aid in rets.columns and rets[aid].notna().sum() >= _MIN_OVERLAP
    ]
    rets = rets[analyzed].dropna()
    if rets.empty or len(rets) < _MIN_OVERLAP or len(analyzed) == 0:
        return RiskSummary(
            window_days=window_days, as_of=None, n_assets=n_assets, n_analyzed=len(analyzed),
            data_sufficient=False,
            note="Sem janela comum suficiente entre os ativos da carteira.",
        )

    as_of = rets.index[-1]
    as_of = as_of.date() if hasattr(as_of, "date") else as_of

    # pesos atuais (por valor) só dos ativos analisados
    weights = _current_weights(db, portfolio, analyzed)
    w = np.array([weights.get(aid, 0.0) for aid in analyzed])
    w = np.ones(len(analyzed)) / len(analyzed) if w.sum() == 0 else w / w.sum()

    cov = rets.cov().values
    port_daily = rets.values @ w
    vol_daily = float(np.sqrt(w @ cov @ w))
    vol_annual = vol_daily * np.sqrt(TRADING_DAYS)

    total_return = float(np.prod(1 + port_daily) - 1)
    ret_annual = (1 + total_return) ** (TRADING_DAYS / len(port_daily)) - 1

    first = rets.index[0]
    first_date = first.date() if hasattr(first, "date") else first
    rf_annual, rf_label = _rf_annual(db, first_date, len(port_daily))
    sharpe = None
    if vol_annual > 0 and rf_annual is not None:
        sharpe = round((ret_annual - rf_annual / 100) / vol_annual, 2)

    ibov = _ibov_returns(db, first_date)
    beta = None
    if not ibov.empty:
        joined = pd.DataFrame({"p": pd.Series(port_daily, index=rets.index), "m": ibov}).dropna()
        if len(joined) >= _MIN_OVERLAP and joined["m"].var() > 0:
            beta = round(float(joined["p"].cov(joined["m"]) / joined["m"].var()), 2)

    # drawdown sobre o valor sintético da carteira
    value = pd.Series((1 + port_daily).cumprod(), index=rets.index)
    max_dd, dd_peak, dd_trough, recovered, underwater = _drawdown(value)

    # contribuições ao risco
    marginal = cov @ w
    contrib = w * marginal
    contrib_pct = contrib / contrib.sum() * 100 if contrib.sum() else np.zeros_like(contrib)
    contributions = sorted(
        (
            {
                "ticker": assets[aid].ticker,
                "weight": round(w[i] * 100, 1),
                "risk_contribution": round(float(contrib_pct[i]), 1),
            }
            for i, aid in enumerate(analyzed)
        ),
        key=lambda x: -x["risk_contribution"],
    )

    concentration = _concentration(db, portfolio, assets)
    correlation = _correlation(rets, assets, analyzed)
    diversification = _diversification(w, concentration, correlation)
    risk_score = _risk_score(db, portfolio, vol_annual, max_dd, concentration, assets)
    alerts = _alerts(concentration, vol_annual, max_dd, correlation)

    return RiskSummary(
        window_days=len(port_daily),
        as_of=as_of,
        n_assets=n_assets,
        n_analyzed=len(analyzed),
        data_sufficient=True,
        note=None
        if len(analyzed) == n_assets
        else f"{n_assets - len(analyzed)} ativo(s) sem histórico suficiente ficaram de fora.",
        volatility_annual_pct=round(vol_annual * 100, 2),
        return_annual_pct=round(ret_annual * 100, 2),
        risk_free_annual_pct=rf_annual,
        risk_free_label=rf_label,
        sharpe=sharpe,
        beta=beta,
        max_drawdown_pct=max_dd,
        drawdown_peak=dd_peak,
        drawdown_trough=dd_trough,
        drawdown_recovered=recovered,
        underwater=underwater,
        concentration=concentration,
        correlation=correlation,
        diversification=diversification,
        risk_score=risk_score,
        contributions=contributions,
        alerts=alerts,
    )


def _current_weights(db: Session, portfolio: Portfolio, asset_ids: list[int]) -> dict[int, float]:
    from app.models import AssetPriceLatest

    latest = {
        r.asset_id: r
        for r in db.scalars(
            select(AssetPriceLatest).where(AssetPriceLatest.asset_id.in_(asset_ids))
        )
    }
    out: dict[int, float] = {}
    for pos in portfolio.positions:
        pl = latest.get(pos.asset_id)
        if pl and pl.price is not None:
            out[pos.asset_id] = pl.price * pos.quantity
    return out


def _concentration(db: Session, portfolio: Portfolio, assets: dict[int, Asset]) -> dict:
    weights = _current_weights(db, portfolio, [p.asset_id for p in portfolio.positions])
    total = sum(weights.values()) or 1.0
    ws = sorted((v / total for v in weights.values()), reverse=True)
    hhi = sum(x * x for x in ws)
    sectors: dict[str, float] = {}
    for pos in portfolio.positions:
        v = weights.get(pos.asset_id, 0.0)
        sec = asset_sector(assets.get(pos.asset_id)) or "Sem setor"
        sectors[sec] = sectors.get(sec, 0.0) + v
    by_sector = sorted(
        ({"sector": s, "weight": round(v / total * 100, 1)} for s, v in sectors.items()),
        key=lambda x: -x["weight"],
    )
    return {
        "top1": round(sum(ws[:1]) * 100, 1),
        "top3": round(sum(ws[:3]) * 100, 1),
        "top5": round(sum(ws[:5]) * 100, 1),
        "hhi": round(hhi, 3),
        "by_sector": by_sector,
    }


def _correlation(rets: pd.DataFrame, assets: dict[int, Asset], analyzed: list[int]) -> dict:
    if len(analyzed) < 2:
        return {"tickers": [], "matrix": [], "high_pairs": [], "avg": None}
    corr = rets.corr()
    tickers = [assets[aid].ticker for aid in analyzed]
    n = len(analyzed)
    matrix = [[round(float(corr.iloc[i, j]), 2) for j in range(n)] for i in range(n)]
    high_pairs = []
    vals = []
    for i in range(n):
        for j in range(i + 1, n):
            rho = float(corr.iloc[i, j])
            vals.append(rho)
            if rho >= _HIGH_CORR:
                high_pairs.append({"a": tickers[i], "b": tickers[j], "rho": round(rho, 2)})
    return {
        "tickers": tickers,
        "matrix": matrix,
        "high_pairs": sorted(high_pairs, key=lambda x: -x["rho"]),
        "avg": round(float(np.mean(vals)), 2) if vals else None,
    }


def _diversification(w: np.ndarray, concentration: dict, correlation: dict) -> dict:
    n = len(w)
    n_score = min(n / 18, 1.0) * 100
    hhi_score = (1 - concentration["hhi"]) * 100
    n_sectors = len(concentration.get("by_sector", []))
    sector_score = min(n_sectors / 8, 1.0) * 100
    avg_corr = correlation.get("avg")
    corr_score = (1 - avg_corr) * 100 if avg_corr is not None else 50.0
    components = [
        {"name": "Número de ativos", "weight": 25, "value": round(n_score, 1)},
        {"name": "1 − concentração (HHI)", "weight": 30, "value": round(hhi_score, 1)},
        {"name": "Número de setores", "weight": 20, "value": round(sector_score, 1)},
        {"name": "1 − correlação média", "weight": 25, "value": round(corr_score, 1)},
    ]
    score = sum(c["value"] * c["weight"] for c in components) / 100
    return {"score": round(score, 1), "components": components}


def _risk_score(
    db: Session, portfolio: Portfolio, vol_annual: float, max_dd: float,
    concentration: dict, assets: dict[int, Asset],
) -> dict:
    # componentes normalizados 0..100 (maior = mais arriscado)
    vol_c = min(vol_annual / 0.45, 1.0) * 100  # 45% a.a. -> topo
    dd_c = min(abs(max_dd) / 50, 1.0) * 100
    conc_c = min(concentration["hhi"] / 0.4, 1.0) * 100

    # endividamento médio ponderado (DL/EBITDA) dos ativos, quando disponível
    from app.services.fundamentals import load_fundamentals

    weights = _current_weights(db, portfolio, [p.asset_id for p in portfolio.positions])
    total = sum(weights.values()) or 1.0
    fund = load_fundamentals(db, list(weights))
    debt_num = 0.0
    debt_w = 0.0
    for aid, wv in weights.items():
        f = fund.get(aid)
        if f and f.net_debt_ebitda is not None and f.net_debt_ebitda >= 0:
            debt_num += (wv / total) * f.net_debt_ebitda
            debt_w += wv / total
    debt_c = min((debt_num / debt_w) / 4, 1.0) * 100 if debt_w else None

    comps = [
        {"name": "Volatilidade anualizada", "weight": 0.35, "value": round(vol_c, 1)},
        {"name": "Max drawdown", "weight": 0.25, "value": round(dd_c, 1)},
        {"name": "Concentração (HHI)", "weight": 0.20, "value": round(conc_c, 1)},
    ]
    if debt_c is not None:
        comps.append(
            {"name": "Endividamento médio (DL/EBITDA)", "weight": 0.20, "value": round(debt_c, 1)}
        )
    wsum = sum(c["weight"] for c in comps)
    score = sum(c["value"] * c["weight"] for c in comps) / wsum
    band = "Alto" if score >= 66 else "Moderado" if score >= 33 else "Baixo"
    return {"value": round(score, 1), "band": band, "components": comps}


def _alerts(
    concentration: dict, vol_annual: float, max_dd: float, correlation: dict
) -> list[RiskAlert]:
    out: list[RiskAlert] = []
    if concentration["top3"] > _CONC_TOP3:
        out.append(
            RiskAlert(
                "MEDIUM",
                "Concentração elevada",
                f"Os 3 maiores ativos somam {concentration['top3']:.0f}% da carteira "
                f"(limite de referência: {_CONC_TOP3:.0f}%).",
            )
        )
    if concentration["hhi"] > _CONC_HHI:
        out.append(
            RiskAlert(
                "MEDIUM",
                "Baixa diversificação (HHI)",
                f"HHI = {concentration['hhi']:.2f}, acima de {_CONC_HHI:.2f} — a carteira se "
                "comporta como se tivesse poucos ativos.",
            )
        )
    for s in concentration.get("by_sector", [])[:1]:
        if s["weight"] > _CONC_SECTOR:
            out.append(
                RiskAlert(
                    "MEDIUM",
                    "Exposição setorial elevada",
                    f"O setor {s['sector']} representa {s['weight']:.0f}% da carteira "
                    f"(limite de referência: {_CONC_SECTOR:.0f}%).",
                )
            )
    if vol_annual > 0.30:
        out.append(
            RiskAlert(
                "LOW",
                "Volatilidade alta",
                f"Volatilidade anualizada de {vol_annual * 100:.0f}% na janela analisada.",
            )
        )
    if correlation.get("high_pairs"):
        p = correlation["high_pairs"][0]
        out.append(
            RiskAlert(
                "LOW",
                "Ativos muito correlacionados",
                f"{p['a']} e {p['b']} têm correlação {p['rho']:.2f} — pouca diversificação.",
            )
        )
    return out
