"""Histórico da Carteira Quantitativa Ótima: gravar, listar, comparar e medir.

Os snapshots são append-only. O desempenho "desde a data" é HIPOTÉTICO: mantém os
pesos do snapshot (compra e segura, sem rebalancear, custos ou impostos) até o
último preço disponível e compara com IBOV e CDI no mesmo período. Não é
rentabilidade realizada de ninguém — é como a recomendação do modelo evoluiu.
"""

from __future__ import annotations

import bisect
import contextlib
import hashlib
import json
from dataclasses import asdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engines.model_portfolio import OptimalPortfolio, build_optimal_portfolio
from app.models import (
    Asset,
    AssetPriceHistory,
    MarketIndicator,
    MarketIndicatorHistory,
    ModelPortfolioSnapshot,
    Portfolio,
)
from app.schemas.model_portfolio import OptimalPortfolioOut

DEFAULT_ASSETS = 12
DEFAULT_LOOKBACK = 504

# --------------------------------------------------------------------------- #
# Carteira-referência (benchmark): a mesma Carteira Quantitativa Ótima, mas
# materializada como uma Portfolio de verdade (com posições), sempre rebalanceada
# para os pesos mais recentes — serve de base padrão de comparação na Dashboard.
# --------------------------------------------------------------------------- #
BENCHMARK_NAME = "Carteira Quantitativa Ótima"
BENCHMARK_NOTIONAL = 100_000.0
MIN_LOOKBACK_DAYS = 504  # piso pedido: pelo menos ~2 anos de histórico
MAX_LOOKBACK_DAYS = 1260  # teto: até ~5 anos, usa o máximo disponível nesse intervalo


def get_benchmark_portfolio(db: Session) -> Portfolio | None:
    return db.scalar(select(Portfolio).where(Portfolio.is_model_benchmark.is_(True)))


def _get_or_create_benchmark_portfolio(db: Session) -> Portfolio:
    p = get_benchmark_portfolio(db)
    if p is not None:
        return p
    p = Portfolio(name=BENCHMARK_NAME, is_default=False, is_model_benchmark=True)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def sync_optimal_benchmark(
    db: Session, target_count: int = DEFAULT_ASSETS
) -> tuple[Portfolio, OptimalPortfolio]:
    """Recalcula a Carteira Quantitativa Ótima com o MAIOR histórico disponível (até
    ~5 anos, nunca menos que ~2) e rebalanceia a carteira-referência (real, com
    posições) para os pesos atuais. Também grava a foto imutável no histórico do
    modelo. Idempotente e barata o bastante para chamar a cada abertura da
    plataforma — se os pesos não mudaram desde a última vez, só reescreve os
    mesmos valores."""
    result = build_optimal_portfolio(db, target_count=target_count, lookback_days=MAX_LOOKBACK_DAYS)
    portfolio = _get_or_create_benchmark_portfolio(db)
    if not result.data_ok or not result.holdings or result.lookback_days < MIN_LOOKBACK_DAYS:
        return portfolio, result

    from app.services import portfolio as svc  # import tardio evita ciclo de import

    wanted = {h.ticker for h in result.holdings}
    for pos in list(portfolio.positions):
        if pos.asset.ticker not in wanted:
            svc.remove_position(db, portfolio, pos.asset.ticker)
    for h in result.holdings:
        if not h.price or h.price <= 0:
            continue
        qty = BENCHMARK_NOTIONAL * h.weight_pct / 100 / h.price
        svc.upsert_position(
            db,
            portfolio,
            h.ticker,
            qty,
            h.price,
            note=f"Carteira Quantitativa Ótima ({result.methodology_version}); "
            f"peso-alvo {h.weight_pct}%",
        )

    with contextlib.suppress(ValueError):
        save_snapshot(
            db, result, trigger="AUTO", target_count=target_count, lookback=MAX_LOOKBACK_DAYS
        )

    return portfolio, result


def _fingerprint(result: OptimalPortfolio, target_count: int, lookback: int) -> str:
    key = {
        "as_of": str(result.as_of),
        "n": target_count,
        "lb": lookback,
        "m": result.methodology_version,
        "w": sorted((h.ticker, round(h.weight_pct, 2)) for h in result.holdings),
    }
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()


def save_snapshot(
    db: Session,
    result: OptimalPortfolio,
    *,
    trigger: str,
    target_count: int,
    lookback: int,
) -> tuple[ModelPortfolioSnapshot, bool]:
    """Grava uma foto imutável. Retorna (snapshot, criado). Se já existe uma foto
    idêntica (mesma data, parâmetros e pesos), devolve a existente sem duplicar."""
    if not result.data_ok or result.as_of is None or not result.holdings:
        raise ValueError(result.note or "Carteira sem dados suficientes para registrar.")

    fp = _fingerprint(result, target_count, lookback)
    existing = db.scalar(
        select(ModelPortfolioSnapshot).where(ModelPortfolioSnapshot.fingerprint == fp)
    )
    if existing is not None:
        return existing, False

    out = OptimalPortfolioOut(**asdict(result))
    snap = ModelPortfolioSnapshot(
        as_of=result.as_of,
        trigger=trigger,
        target_count=target_count,
        lookback_days=lookback,
        n_pool=result.n_pool,
        n_holdings=result.n_holdings,
        methodology_version=result.methodology_version,
        risk_free_annual_pct=result.risk_free_annual_pct,
        expected_return_pct=result.expected_return_pct,
        expected_volatility_pct=result.expected_volatility_pct,
        expected_sharpe=result.expected_sharpe,
        avg_correlation=result.avg_correlation,
        weights={h.ticker: h.weight_pct for h in result.holdings},
        payload=out.model_dump(mode="json"),
        fingerprint=fp,
    )
    db.add(snap)
    db.commit()
    db.refresh(snap)
    return snap, True


def auto_snapshot(
    db: Session, target_count: int = DEFAULT_ASSETS, lookback: int = DEFAULT_LOOKBACK
) -> ModelPortfolioSnapshot | None:
    """Chamado após atualizações de dados. Silencioso se não há dados suficientes."""
    result = build_optimal_portfolio(db, target_count=target_count, lookback_days=lookback)
    if not result.data_ok:
        return None
    snap, _ = save_snapshot(
        db, result, trigger="AUTO", target_count=target_count, lookback=lookback
    )
    return snap


# --------------------------------------------------------------------------- #
# desempenho desde a data do snapshot (hipotético, compra e segura)
# --------------------------------------------------------------------------- #
Series = tuple[list[date], list[float]]


def _price_series(db: Session, tickers: set[str], start: date) -> dict[str, Series]:
    if not tickers:
        return {}
    rows = db.execute(
        select(Asset.ticker, AssetPriceHistory.date, AssetPriceHistory.adj_close)
        .join(Asset, Asset.id == AssetPriceHistory.asset_id)
        .where(Asset.ticker.in_(tickers), AssetPriceHistory.date >= start)
        .order_by(AssetPriceHistory.date)
    ).all()
    out: dict[str, tuple[list[date], list[float]]] = {}
    for tk, d, px in rows:
        if px is None:
            continue
        ds, ps = out.setdefault(tk, ([], []))
        ds.append(d)
        ps.append(px)
    return out


def _indicator(db: Session, code: str, start: date) -> Series:
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == code))
    if ind is None:
        return [], []
    rows = db.execute(
        select(MarketIndicatorHistory.ref_date, MarketIndicatorHistory.value)
        .where(
            MarketIndicatorHistory.indicator_id == ind.id,
            MarketIndicatorHistory.ref_date >= start,
        )
        .order_by(MarketIndicatorHistory.ref_date)
    ).all()
    return [r[0] for r in rows], [r[1] for r in rows]


def _at_or_before(series: Series, d: date) -> float | None:
    ds, ps = series
    i = bisect.bisect_right(ds, d) - 1
    return ps[i] if i >= 0 else None


def _performance(
    snap: ModelPortfolioSnapshot,
    prices: dict[str, Series],
    ibov: Series,
    cdi: Series,
) -> dict:
    """Retorno hipotético desde ``snap.as_of`` até o último preço de cada ativo."""
    by_asset = []
    num = 0.0
    covered = 0.0
    end_dates: list[date] = []
    for tk, w in snap.weights.items():
        s = prices.get(tk)
        if not s or not s[0]:
            continue
        p0 = _at_or_before(s, snap.as_of)
        p1 = s[1][-1]
        if not p0 or s[0][-1] <= snap.as_of:
            continue
        r = p1 / p0 - 1
        by_asset.append({"ticker": tk, "weight_pct": w, "return_pct": round(r * 100, 2)})
        num += w * r
        covered += w
        end_dates.append(s[0][-1])

    total_w = sum(snap.weights.values()) or 1.0
    if not end_dates or covered <= 0:
        return {
            "days_elapsed": 0,
            "end_date": None,
            "return_pct": None,
            "ibov_pct": None,
            "cdi_pct": None,
            "excess_vs_ibov_pp": None,
            "excess_vs_cdi_pp": None,
            "coverage_pct": 0.0,
            "by_asset": [],
        }

    end = max(end_dates)
    ret = num / covered * 100  # renormaliza pelos ativos com preço

    ib0 = _at_or_before(ibov, snap.as_of)
    ib1 = _at_or_before(ibov, end)
    ibov_pct = (ib1 / ib0 - 1) * 100 if ib0 and ib1 else None

    cdi_pct = None
    if cdi[0]:
        f = 1.0
        for d, v in zip(*cdi, strict=False):
            if snap.as_of < d <= end:
                f *= 1 + v / 100.0
        cdi_pct = (f - 1) * 100

    return {
        "days_elapsed": (end - snap.as_of).days,
        "end_date": end,
        "return_pct": round(ret, 2),
        "ibov_pct": None if ibov_pct is None else round(ibov_pct, 2),
        "cdi_pct": None if cdi_pct is None else round(cdi_pct, 2),
        "excess_vs_ibov_pp": None if ibov_pct is None else round(ret - ibov_pct, 2),
        "excess_vs_cdi_pp": None if cdi_pct is None else round(ret - cdi_pct, 2),
        "coverage_pct": round(covered / total_w * 100, 1),
        "by_asset": sorted(by_asset, key=lambda x: -x["weight_pct"]),
    }


def performances(db: Session, snaps: list[ModelPortfolioSnapshot]) -> dict[int, dict]:
    """Desempenho desde a data de cada snapshot (uma leitura de preços para todos)."""
    if not snaps:
        return {}
    start = min(s.as_of for s in snaps)
    tickers = {tk for s in snaps for tk in s.weights}
    prices = _price_series(db, tickers, start)
    ibov = _indicator(db, "IBOV", start)
    cdi = _indicator(db, "CDI_DAILY", start)
    return {s.id: _performance(s, prices, ibov, cdi) for s in snaps}


# --------------------------------------------------------------------------- #
def compare(a: ModelPortfolioSnapshot, b: ModelPortfolioSnapshot) -> dict:
    """Diferença de ``a`` (mais antigo) para ``b`` (mais novo)."""
    wa, wb = a.weights, b.weights
    entered = [{"ticker": t, "weight_pct": wb[t]} for t in wb if t not in wa]
    exited = [{"ticker": t, "weight_pct": wa[t]} for t in wa if t not in wb]
    changed = [
        {
            "ticker": t,
            "from_pct": wa[t],
            "to_pct": wb[t],
            "delta_pp": round(wb[t] - wa[t], 2),
        }
        for t in wa
        if t in wb
    ]
    changed.sort(key=lambda x: -abs(x["delta_pp"]))
    turnover = 0.5 * sum(abs(wb.get(t, 0.0) - wa.get(t, 0.0)) for t in set(wa) | set(wb))

    def d(field: str) -> float | None:
        va, vb = getattr(a, field), getattr(b, field)
        return None if va is None or vb is None else round(vb - va, 2)

    return {
        "entered": sorted(entered, key=lambda x: -x["weight_pct"]),
        "exited": sorted(exited, key=lambda x: -x["weight_pct"]),
        "changed": changed,
        "turnover_pct": round(turnover, 2),
        "delta": {
            "expected_return_pct": d("expected_return_pct"),
            "expected_volatility_pct": d("expected_volatility_pct"),
            "expected_sharpe": d("expected_sharpe"),
            "n_holdings": b.n_holdings - a.n_holdings,
        },
        "same_methodology": a.methodology_version == b.methodology_version,
    }
