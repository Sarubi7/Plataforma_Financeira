"""Otimização de PESOS de uma carteira existente (máx. Sharpe) — Fase 16.

Mantém o conjunto de ativos que o usuário já escolheu e recalcula quanto alocar em
cada um para maximizar o Índice de Sharpe esperado, dado o histórico de preços — sem
aportar nem retirar capital (o valor hoje alocado nos ativos reotimizados é preservado,
só redistribuído entre eles).

MESMAS LIMITAÇÕES da Carteira Quantitativa Ótima (docs/01-metodologia.md §16):
retorno esperado é a média histórica anualizada, encolhida para a média do grupo
(Stein) — não é previsão; a covariância é do passado; custos e impostos não são
modelados. Ativos sem preço atual ou sem histórico suficiente ficam de fora (quantidade
mantida) e são informados na resposta.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Asset,
    AssetPriceHistory,
    AssetPriceLatest,
    MarketIndicator,
    MarketIndicatorHistory,
    Portfolio,
)
from app.services.portfolio import remove_position, upsert_position

TRADING_DAYS = 252
_MIN_OVERLAP = 120   # ~6 meses de pregões em comum, mínimo para reotimizar pesos
_HIST_SHRINK = 0.5   # encolhimento da média histórica para a média do grupo (Stein)
_COV_SHRINK = 0.15   # encolhimento da covariância para a diagonal
_DROP_BELOW = 0.005  # peso-alvo abaixo disso -> zera a posição (sai da carteira)
_MULTISTART = 6

METHODOLOGY = (
    "Pesos recalculados para maximizar o Índice de Sharpe esperado: retorno histórico "
    "anualizado (encolhido para a média do grupo) contra a covariância histórica dos "
    "próprios ativos da carteira. É uma estimativa com base no passado, não uma previsão "
    "nem recomendação — custos e impostos de rebalanceamento não são modelados. Ao "
    "aplicar, o preço médio dos ativos reajustados passa a ser o preço atual."
)


@dataclass(slots=True)
class OptimizedHolding:
    ticker: str
    name: str
    price: float | None
    current_quantity: float
    current_value: float | None
    current_weight_pct: float | None
    target_weight_pct: float | None
    target_quantity: float | None
    target_value: float | None
    included: bool
    exclude_reason: str | None = None


@dataclass(slots=True)
class OptimizationResult:
    data_ok: bool
    note: str | None
    n_assets: int
    n_included: int
    lookback_days: int
    as_of: date | None
    capital_considered: float
    weight_cap_pct: float
    risk_free_annual_pct: float | None
    current_return_pct: float | None
    current_volatility_pct: float | None
    current_sharpe: float | None
    optimized_return_pct: float | None
    optimized_volatility_pct: float | None
    optimized_sharpe: float | None
    avg_correlation: float | None
    holdings: list[OptimizedHolding] = field(default_factory=list)


# --------------------------------------------------------------------------- #
def _rf_annual(db: Session) -> float | None:
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == "CDI_DAILY"))
    if ind is None:
        return None
    rows = db.execute(
        select(MarketIndicatorHistory.value)
        .where(MarketIndicatorHistory.indicator_id == ind.id)
        .order_by(MarketIndicatorHistory.ref_date.desc())
        .limit(TRADING_DAYS)
    ).all()
    if not rows:
        return None
    daily = float(np.mean([1 + r[0] / 100.0 for r in rows]))
    return daily**TRADING_DAYS - 1


def _returns_frame(db: Session, asset_ids: list[int], lookback: int) -> pd.DataFrame:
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


def _expected_returns(rets: pd.DataFrame) -> np.ndarray:
    hist = (1 + rets.mean().to_numpy()) ** TRADING_DAYS - 1
    grand = float(hist.mean())
    return grand + (1 - _HIST_SHRINK) * (hist - grand)


def _shrink_cov(cov: np.ndarray) -> np.ndarray:
    return (1 - _COV_SHRINK) * cov + _COV_SHRINK * np.diag(np.diag(cov))


def _max_sharpe(mu: np.ndarray, cov: np.ndarray, rf: float, w_cap: float) -> np.ndarray:
    n = len(mu)

    def neg_sharpe(w: np.ndarray) -> float:
        vol = float(np.sqrt(w @ cov @ w))
        return -(w @ mu - rf) / vol if vol > 1e-9 else 0.0

    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1.0}]
    bounds = [(0.0, w_cap)] * n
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


def _stats(w: np.ndarray, mu: np.ndarray, cov: np.ndarray, rf: float) -> tuple[float, float, float]:
    ret = float(w @ mu)
    vol = float(np.sqrt(w @ cov @ w))
    sharpe = (ret - rf) / vol if vol > 1e-9 else 0.0
    return ret, vol, sharpe


def _unavailable(
    n_assets: int, rf: float | None, lookback: int, note: str,
    holdings: list[OptimizedHolding] | None = None,
) -> OptimizationResult:
    return OptimizationResult(
        data_ok=False, note=note, n_assets=n_assets, n_included=0, lookback_days=lookback,
        as_of=None, capital_considered=0.0, weight_cap_pct=100.0,
        risk_free_annual_pct=round(rf * 100, 2) if rf is not None else None,
        current_return_pct=None, current_volatility_pct=None, current_sharpe=None,
        optimized_return_pct=None, optimized_volatility_pct=None, optimized_sharpe=None,
        avg_correlation=None, holdings=holdings or [],
    )


def _excluded_holding(assets: dict, latest: dict, pos, reason: str) -> OptimizedHolding:
    a = assets.get(pos.asset_id)
    pl = latest.get(pos.asset_id)
    price = pl.price if pl else None
    return OptimizedHolding(
        ticker=a.ticker if a else str(pos.asset_id),
        name=a.name if a else "",
        price=price,
        current_quantity=pos.quantity,
        current_value=round(price * pos.quantity, 2) if price is not None else None,
        current_weight_pct=None,
        target_weight_pct=None,
        target_quantity=None,
        target_value=None,
        included=False,
        exclude_reason=reason,
    )


# --------------------------------------------------------------------------- #
def optimize_portfolio(
    db: Session, portfolio: Portfolio, lookback_days: int = 504
) -> OptimizationResult:
    lookback_days = max(126, min(int(lookback_days), 1260))
    positions = list(portfolio.positions)
    n_assets = len(positions)
    rf = _rf_annual(db)

    if n_assets < 2:
        return _unavailable(
            n_assets, rf, lookback_days,
            "É preciso ao menos 2 ativos na carteira para otimizar os pesos entre eles.",
        )

    asset_ids = [p.asset_id for p in positions]
    assets = {a.id: a for a in db.scalars(select(Asset).where(Asset.id.in_(asset_ids)))}
    latest = {
        r.asset_id: r
        for r in db.scalars(select(AssetPriceLatest).where(AssetPriceLatest.asset_id.in_(asset_ids)))
    }

    priced_ids = [p.asset_id for p in positions if latest.get(p.asset_id) and latest[p.asset_id].price]
    rets = _returns_frame(db, priced_ids, lookback_days) if len(priced_ids) >= 2 else pd.DataFrame()
    analyzable = (
        [aid for aid in rets.columns if rets[aid].notna().sum() >= _MIN_OVERLAP] if not rets.empty else []
    )
    rets = rets[analyzable].dropna() if analyzable else rets

    if len(analyzable) < 2 or rets.empty or len(rets) < _MIN_OVERLAP:
        holdings = [
            _excluded_holding(
                assets, latest, pos,
                "Sem preço atual." if not (latest.get(pos.asset_id) and latest[pos.asset_id].price)
                else "Histórico de preços insuficiente.",
            )
            for pos in positions
        ]
        return _unavailable(
            n_assets, rf, lookback_days,
            "Histórico de preços em comum insuficiente entre os ativos da carteira "
            f"(mínimo de {_MIN_OVERLAP} pregões em comum).",
            holdings,
        )

    order = list(rets.columns)
    by_asset_id = {p.asset_id: p for p in positions}
    prices = {aid: latest[aid].price for aid in order}
    values = {aid: prices[aid] * by_asset_id[aid].quantity for aid in order}
    capital = sum(values.values())

    cov = _shrink_cov(rets.cov().to_numpy() * TRADING_DAYS)
    mu = _expected_returns(rets)
    rf_eff = rf if rf is not None else 0.0

    n = len(order)
    w_cap = 1.0 if n <= 2 else min(max(0.35, 1.5 / n), 1.0)

    w_current = np.array([values[aid] for aid in order])
    w_current = w_current / w_current.sum()
    w_opt = _max_sharpe(mu, cov, rf_eff, w_cap)

    cur_ret, cur_vol, cur_sharpe = _stats(w_current, mu, cov, rf_eff)
    opt_ret, opt_vol, opt_sharpe = _stats(w_opt, mu, cov, rf_eff)

    as_of = rets.index[-1]
    as_of = as_of.date() if hasattr(as_of, "date") else as_of

    avg_corr = None
    if n > 1:
        corr = rets.corr().to_numpy()
        iu = np.triu_indices(n, 1)
        avg_corr = round(float(corr[iu].mean()), 2)

    holdings: list[OptimizedHolding] = []
    for k, aid in enumerate(order):
        a = assets.get(aid)
        target_w = float(w_opt[k])
        drop = target_w < _DROP_BELOW
        target_value = 0.0 if drop else target_w * capital
        holdings.append(
            OptimizedHolding(
                ticker=a.ticker if a else str(aid),
                name=a.name if a else "",
                price=prices[aid],
                current_quantity=by_asset_id[aid].quantity,
                current_value=round(values[aid], 2),
                current_weight_pct=round(float(w_current[k]) * 100, 2),
                target_weight_pct=round(target_w * 100, 2),
                target_quantity=None if drop else round(target_value / prices[aid], 4),
                target_value=round(target_value, 2),
                included=True,
            )
        )

    for pos in positions:
        if pos.asset_id in order:
            continue
        holdings.append(
            _excluded_holding(
                assets, latest, pos,
                "Sem preço atual." if not (latest.get(pos.asset_id) and latest[pos.asset_id].price)
                else "Histórico de preços insuficiente.",
            )
        )

    holdings.sort(key=lambda h: (not h.included, -(h.target_weight_pct or h.current_weight_pct or 0)))

    n_excluded = n_assets - len(order)
    note = (
        f"{n_excluded} ativo(s) fora da reotimização (sem preço ou histórico suficiente) "
        "— quantidade mantida."
        if n_excluded
        else None
    )

    return OptimizationResult(
        data_ok=True,
        note=note,
        n_assets=n_assets,
        n_included=len(order),
        lookback_days=len(rets),
        as_of=as_of,
        capital_considered=round(capital, 2),
        weight_cap_pct=round(w_cap * 100, 1),
        risk_free_annual_pct=round(rf_eff * 100, 2) if rf is not None else None,
        current_return_pct=round(cur_ret * 100, 2),
        current_volatility_pct=round(cur_vol * 100, 2),
        current_sharpe=round(cur_sharpe, 2),
        optimized_return_pct=round(opt_ret * 100, 2),
        optimized_volatility_pct=round(opt_vol * 100, 2),
        optimized_sharpe=round(opt_sharpe, 2),
        avg_correlation=avg_corr,
        holdings=holdings,
    )


def apply_optimization(db: Session, portfolio: Portfolio, result: OptimizationResult) -> int:
    """Aplica os pesos otimizados: atualiza a quantidade dos ativos incluídos (preço
    médio passa a ser o preço atual) e remove os que zeraram. Ativos fora da
    reotimização não são alterados. Retorna quantas posições foram alteradas."""
    notes = {pos.asset.ticker: pos.note for pos in portfolio.positions}
    changed = 0
    for h in result.holdings:
        if not h.included:
            continue
        if h.target_quantity is None or h.target_quantity <= 0:
            if remove_position(db, portfolio, h.ticker):
                changed += 1
            continue
        upsert_position(db, portfolio, h.ticker, h.target_quantity, h.price, notes.get(h.ticker))
        changed += 1
    return changed
