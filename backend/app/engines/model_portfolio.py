"""Carteira quantitativa ótima (risco-retorno) — Fase 7.

Combina ANÁLISE FUNDAMENTALISTA (filtro de qualidade + tilt de retorno esperado
pelo Fundamental Score) com o HISTÓRICO de preços (matriz de covariância) numa
otimização de máxima razão de Sharpe, com limites de peso por ativo e por setor.

LIMITAÇÕES (expostas na interface):
- Retornos esperados são ESTIMATIVAS com erro elevado. Usamos a média histórica
  encolhida para a média transversal (Stein) somada a um tilt fundamentalista —
  não é uma previsão.
- A covariância é do passado; correlações mudam.
- É um MODELO QUANTITATIVO, não recomendação. Custos, impostos e rebalanceamento
  não são modelados.

Fórmulas: docs/01-metodologia.md §16 (Carteira Quantitativa).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import METHODOLOGY_VERSION
from app.models import (
    Asset,
    AssetPriceHistory,
    AssetPriceLatest,
    CompanyFundamentals,
    MarketIndicator,
    MarketIndicatorHistory,
)
from app.services.assets import asset_sector
from app.services.fundamentals import load_fundamentals

TRADING_DAYS = 252

_POOL_SIZE = 40          # candidatas por Fundamental Score (após filtro de qualidade)
_MIN_HISTORY = 200       # pregões em comum mínimos para entrar na otimização
_MIN_ADTV = 3_000_000.0  # volume financeiro médio diário mínimo (R$), 60 pregões
_ASSET_CAP = 0.15        # teto por ativo na carteira final
_ASSET_FLOOR = 0.03      # piso por ativo (diversificação mínima) na carteira final
_SECTOR_CAP = 0.30       # teto por setor
_COV_SHRINK = 0.15       # encolhimento da covariância para a diagonal
_HIST_SHRINK = 0.60      # encolhimento da média histórica para a média transversal
_HIST_WEIGHT = 0.40      # peso da média histórica no retorno esperado (excesso)
_FUND_WEIGHT = 0.60      # peso do tilt fundamentalista
_FUND_SPREAD = 0.10      # amplitude do tilt: score alto -> +5% a.a.; baixo -> -5%
_MULTISTART = 6


# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class Holding:
    ticker: str
    name: str
    sector: str | None
    weight_pct: float
    fundamental_score: float | None
    expected_return_pct: float
    risk_contribution_pct: float
    price: float | None


@dataclass(slots=True)
class Comparison:
    label: str
    return_pct: float
    volatility_pct: float
    sharpe: float


@dataclass(slots=True)
class FrontierPoint:
    volatility_pct: float
    return_pct: float


@dataclass(slots=True)
class OptimalPortfolio:
    method: str
    lookback_days: int
    as_of: date | None
    risk_free_annual_pct: float
    n_pool: int
    n_holdings: int
    data_ok: bool
    note: str | None = None
    methodology_version: str = METHODOLOGY_VERSION

    holdings: list[Holding] = field(default_factory=list)
    sector_weights: list[dict] = field(default_factory=list)
    expected_return_pct: float = 0.0
    expected_volatility_pct: float = 0.0
    expected_sharpe: float = 0.0
    avg_correlation: float | None = None
    comparison: list[Comparison] = field(default_factory=list)
    frontier: list[FrontierPoint] = field(default_factory=list)


# --------------------------------------------------------------------------- #
def _rf_annual(db: Session) -> float:
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == "CDI_DAILY"))
    if ind is None:
        return 0.105
    rows = db.execute(
        select(MarketIndicatorHistory.value)
        .where(MarketIndicatorHistory.indicator_id == ind.id)
        .order_by(MarketIndicatorHistory.ref_date.desc())
        .limit(TRADING_DAYS)
    ).all()
    if not rows:
        return 0.105
    daily = float(np.mean([1 + r[0] / 100.0 for r in rows]))
    return daily**TRADING_DAYS - 1


def _candidate_pool(
    db: Session,
) -> tuple[list[Asset], dict[int, CompanyFundamentals], dict[int, AssetPriceLatest]]:
    assets = list(
        db.scalars(
            select(Asset)
            .options(selectinload(Asset.company))
            .where(Asset.is_active.is_(True), Asset.type.in_(("STOCK", "UNIT")))
        )
    )
    fund = load_fundamentals(db, [a.id for a in assets])
    latest = {r.asset_id: r for r in db.scalars(select(AssetPriceLatest))}
    adtv = _recent_adtv(db, [a.id for a in assets])

    scored: list[tuple[float, Asset]] = []
    for a in assets:
        f = fund.get(a.id)
        pl = latest.get(a.id)
        if f is None or pl is None or pl.price is None or f.fundamental_score is None:
            continue
        if adtv.get(a.id, 0.0) < _MIN_ADTV:  # liquidez insuficiente para carteira
            continue
        if f.net_income_ttm is not None and f.net_income_ttm <= 0:
            continue
        if f.net_margin is not None and f.net_margin <= 0:
            continue
        if f.roe is not None and f.roe <= 0:
            continue
        if f.net_debt_ebitda is not None and f.net_debt_ebitda > 4:
            continue
        scored.append((f.fundamental_score, a))

    scored.sort(key=lambda x: -x[0])
    pool = [a for _s, a in scored[:_POOL_SIZE]]
    return pool, fund, latest


def _recent_adtv(db: Session, asset_ids: list[int], days: int = 60) -> dict[int, float]:
    """Volume financeiro médio diário (close × volume) nos últimos ~``days`` pregões.

    Janela ancorada na data mais recente do próprio histórico (robusto a atraso)."""
    anchor = db.scalar(
        select(func.max(AssetPriceHistory.date)).where(
            AssetPriceHistory.asset_id.in_(asset_ids)
        )
    )
    if anchor is None:
        return {}
    start = anchor - timedelta(days=int(days * 1.7) + 10)
    rows = db.execute(
        select(AssetPriceHistory.asset_id, AssetPriceHistory.close, AssetPriceHistory.volume)
        .where(AssetPriceHistory.asset_id.in_(asset_ids), AssetPriceHistory.date >= start)
    ).all()
    agg: dict[int, list[float]] = {}
    for aid, close, vol in rows:
        if close and vol:
            agg.setdefault(aid, []).append(close * vol)
    return {aid: float(np.median(v)) for aid, v in agg.items() if v}


def _returns_frame(db: Session, asset_ids: list[int], lookback: int) -> pd.DataFrame:
    # janela ancorada no último preço do próprio histórico (robusto a dados atrasados)
    anchor = db.scalar(
        select(func.max(AssetPriceHistory.date)).where(AssetPriceHistory.asset_id.in_(asset_ids))
    )
    if anchor is None:
        return pd.DataFrame()
    start = anchor - timedelta(days=int(lookback * 1.9) + 45)
    rows = db.execute(
        select(AssetPriceHistory.asset_id, AssetPriceHistory.date, AssetPriceHistory.adj_close)
        .where(AssetPriceHistory.asset_id.in_(asset_ids), AssetPriceHistory.date >= start)
        .order_by(AssetPriceHistory.date)
    ).all()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows, columns=["asset_id", "date", "adj_close"])
    wide = df.pivot_table(index="date", columns="asset_id", values="adj_close").sort_index()
    return wide.pct_change().dropna(how="all").tail(lookback)


def _expected_returns(rets: pd.DataFrame, scores: np.ndarray, rf: float) -> np.ndarray:
    hist = (1 + rets.mean().to_numpy()) ** TRADING_DAYS - 1
    grand = float(hist.mean())
    hist_shrunk = grand + (1 - _HIST_SHRINK) * (hist - grand)

    ranks = scores.argsort().argsort() / max(len(scores) - 1, 1)  # 0..1
    tilt = (ranks - 0.5) * _FUND_SPREAD

    excess = _HIST_WEIGHT * (hist_shrunk - rf) + _FUND_WEIGHT * tilt
    return rf + excess


def _shrink_cov(cov: np.ndarray) -> np.ndarray:
    return (1 - _COV_SHRINK) * cov + _COV_SHRINK * np.diag(np.diag(cov))


def _sector_cons(sectors: list[str | None], cap: float) -> list[dict]:
    cons: list[dict] = []
    for sec in {s for s in sectors if s}:
        idx = np.array([i for i, s in enumerate(sectors) if s == sec])
        cons.append({"type": "ineq", "fun": (lambda w, idx=idx: cap - w[idx].sum())})
    return cons


def _max_sharpe(
    mu: np.ndarray, cov: np.ndarray, sectors: list[str | None], rf: float,
    w_cap: float, sector_cap: float, w_floor: float = 0.0,
) -> np.ndarray:
    n = len(mu)
    if w_floor * n > 1.0:  # inviável -> relaxa o piso
        w_floor = 0.9 / n

    def neg_sharpe(w: np.ndarray) -> float:
        vol = float(np.sqrt(w @ cov @ w))
        return -(w @ mu - rf) / vol if vol > 1e-9 else 0.0

    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1.0}, *_sector_cons(sectors, sector_cap)]
    bounds = [(w_floor, max(w_cap, w_floor))] * n
    rng = np.random.default_rng(7)
    best = None
    for k in range(_MULTISTART):
        w0 = np.full(n, 1 / n) if k == 0 else rng.dirichlet(np.full(n, 3.0))
        res = minimize(
            neg_sharpe, w0, method="SLSQP", bounds=bounds, constraints=cons,
            options={"maxiter": 500, "ftol": 1e-9},
        )
        if res.success and (best is None or res.fun < best.fun):
            best = res
    w = best.x if best is not None else np.full(n, 1 / n)
    w = np.clip(w, 0, None)
    return w / max(w.sum(), 1e-9)


def _min_variance(cov: np.ndarray, w_cap: float) -> np.ndarray:
    n = cov.shape[0]
    res = minimize(
        lambda w: float(w @ cov @ w), np.full(n, 1 / n), method="SLSQP",
        bounds=[(0.0, w_cap)] * n,
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1.0}],
        options={"maxiter": 400},
    )
    w = np.clip(res.x if res.success else np.full(n, 1 / n), 0, None)
    return w / max(w.sum(), 1e-9)


def _stats(w: np.ndarray, mu: np.ndarray, cov: np.ndarray, rf: float) -> tuple[float, float, float]:
    ret = float(w @ mu)
    vol = float(np.sqrt(w @ cov @ w))
    sharpe = (ret - rf) / vol if vol > 1e-9 else 0.0
    return ret, vol, sharpe


def _pct3(triple: tuple[float, float, float]) -> tuple[float, float, float]:
    ret, vol, sharpe = triple
    return round(ret * 100, 2), round(vol * 100, 2), round(sharpe, 2)


def _frontier(mu: np.ndarray, cov: np.ndarray, w_cap: float) -> list[FrontierPoint]:
    n = len(mu)
    out: list[FrontierPoint] = []
    for target in np.linspace(float(mu.min()), float(mu.max()), 12):
        res = minimize(
            lambda w: float(w @ cov @ w), np.full(n, 1 / n), method="SLSQP",
            bounds=[(0.0, w_cap)] * n,
            constraints=[
                {"type": "eq", "fun": lambda w: w.sum() - 1.0},
                {"type": "eq", "fun": (lambda w, t=target: w @ mu - t)},
            ],
            options={"maxiter": 300},
        )
        if res.success:
            vol = float(np.sqrt(res.x @ cov @ res.x))
            out.append(FrontierPoint(round(vol * 100, 2), round(float(target) * 100, 2)))
    return out


def _unavailable(rf: float, n_pool: int, lookback: int, note: str) -> OptimalPortfolio:
    return OptimalPortfolio(
        method="max_sharpe", lookback_days=lookback, as_of=None,
        risk_free_annual_pct=round(rf * 100, 2), n_pool=n_pool, n_holdings=0,
        data_ok=False, note=note,
    )


# --------------------------------------------------------------------------- #
def build_optimal_portfolio(
    db: Session, target_count: int = 12, lookback_days: int = 504
) -> OptimalPortfolio:
    target_count = max(10, min(int(target_count), 15))
    lookback_days = max(252, min(int(lookback_days), 1260))
    rf = _rf_annual(db)

    pool, fund, latest = _candidate_pool(db)
    if len(pool) < target_count:
        return _unavailable(
            rf, len(pool), lookback_days,
            "Poucas empresas passam no filtro de qualidade e têm Fundamental Score.",
        )

    rets = _returns_frame(db, [a.id for a in pool], lookback_days)
    if rets.empty:
        return _unavailable(rf, len(pool), lookback_days, "Sem histórico de preços no pool.")

    keep = [aid for aid in rets.columns if rets[aid].notna().sum() >= _MIN_HISTORY]
    rets = rets[keep].dropna()
    if len(keep) < target_count or len(rets) < _MIN_HISTORY:
        return _unavailable(
            rf, len(keep), lookback_days,
            "Histórico de preços em comum insuficiente para otimizar a carteira.",
        )

    order = list(rets.columns)
    by_id = {a.id: a for a in pool}
    sectors_all = [asset_sector(by_id[aid]) for aid in order]
    scores_all = np.array([fund[aid].fundamental_score or 50.0 for aid in order])

    cov_all = _shrink_cov(rets.cov().to_numpy() * TRADING_DAYS)
    mu_all = _expected_returns(rets, scores_all, rf)

    # 1ª otimização (sem piso) no pool inteiro para ranquear os nomes.
    w_pool = _max_sharpe(mu_all, cov_all, sectors_all, rf, _ASSET_CAP, _SECTOR_CAP)
    n_final = min(target_count, len(order))
    chosen = sorted(np.argsort(-w_pool)[:n_final].tolist())

    sub_order = [order[i] for i in chosen]
    mu = mu_all[chosen]
    cov = cov_all[np.ix_(chosen, chosen)]
    sectors = [sectors_all[i] for i in chosen]
    sub_scores = scores_all[chosen]

    # otimização final: máx. Sharpe com piso de diversificação (todos os nomes entram).
    w = _max_sharpe(mu, cov, sectors, rf, _ASSET_CAP, _SECTOR_CAP, w_floor=_ASSET_FLOOR)

    ret_ann, vol_ann, sharpe = _stats(w, mu, cov, rf)

    marginal = cov @ w
    rc = w * marginal
    rc_pct = rc / rc.sum() * 100 if rc.sum() > 0 else np.zeros_like(rc)

    holdings: list[Holding] = []
    sec_agg: dict[str, float] = {}
    for k, aid in enumerate(sub_order):
        a = by_id[aid]
        sec = sectors[k]
        holdings.append(
            Holding(
                ticker=a.ticker,
                name=a.name,
                sector=sec,
                weight_pct=round(float(w[k]) * 100, 2),
                fundamental_score=round(float(sub_scores[k]), 1),
                expected_return_pct=round(float(mu[k]) * 100, 2),
                risk_contribution_pct=round(float(rc_pct[k]), 1),
                price=latest[aid].price if aid in latest else None,
            )
        )
        label = sec or "Sem setor"
        sec_agg[label] = sec_agg.get(label, 0.0) + float(w[k]) * 100
    holdings.sort(key=lambda h: -h.weight_pct)
    sector_weights = sorted(
        ({"sector": s, "weight_pct": round(v, 2)} for s, v in sec_agg.items()),
        key=lambda x: -x["weight_pct"],
    )

    eq = np.full(len(sub_order), 1 / len(sub_order))
    mv = _min_variance(cov, 0.25)
    comparison = [
        Comparison("Carteira ótima (máx. Sharpe)", round(ret_ann * 100, 2),
                   round(vol_ann * 100, 2), round(sharpe, 2)),
        Comparison("Peso igual", *_pct3(_stats(eq, mu, cov, rf))),
        Comparison("Mínima variância", *_pct3(_stats(mv, mu, cov, rf))),
    ]

    sub_corr = rets[sub_order].corr().to_numpy()
    iu = np.triu_indices(len(sub_order), 1)
    avg_corr = round(float(sub_corr[iu].mean()), 2) if len(sub_order) > 1 else None

    return OptimalPortfolio(
        method="max_sharpe",
        lookback_days=len(rets),
        as_of=rets.index[-1].date() if hasattr(rets.index[-1], "date") else rets.index[-1],
        risk_free_annual_pct=round(rf * 100, 2),
        n_pool=len(order),
        n_holdings=len(holdings),
        data_ok=True,
        holdings=holdings,
        sector_weights=sector_weights,
        expected_return_pct=round(ret_ann * 100, 2),
        expected_volatility_pct=round(vol_ann * 100, 2),
        expected_sharpe=round(sharpe, 2),
        avg_correlation=avg_corr,
        comparison=comparison,
        frontier=_frontier(mu, cov, 0.25),
    )
