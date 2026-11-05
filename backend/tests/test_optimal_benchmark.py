"""Carteira-referência (benchmark) da Carteira Quantitativa Ótima.

Sempre que a plataforma recalcula a carteira ótima (Dashboard, refresh de dados ou
CLI), uma Portfolio real `is_model_benchmark=True` é criada/rebalanceada para os
pesos atuais — base padrão de comparação. Ver app/services/model_portfolio_history.py.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
from sqlalchemy import select

from app.engines.scoring import compute_fundamental_scores
from app.ingestion._common import upsert_indicator_history
from app.models import Asset, AssetPriceHistory, AssetPriceLatest, CompanyFundamentals, Portfolio
from app.services.assets import seed_assets
from app.services.data_sources import source_id_by_key
from app.services.model_portfolio_history import (
    MIN_LOOKBACK_DAYS,
    get_benchmark_portfolio,
    sync_optimal_benchmark,
)
from tests.test_model_portfolio import (
    _SPECS,
    universe,  # noqa: F401  (fixture)
)

FETCHED = datetime(2026, 9, 8, tzinfo=UTC)


@pytest.fixture
def long_universe(db):
    """Mesmo universo de test_model_portfolio, mas com ~2.3 anos de histórico —
    o suficiente para passar do piso de ~2 anos (MIN_LOOKBACK_DAYS) do benchmark."""
    seed_assets(db)
    yahoo = source_id_by_key(db, "yahoo_finance")
    fund_sid = source_id_by_key(db, "fundamentus")
    rng = np.random.default_rng(7)
    n = 600
    days = [date(2024, 1, 2) + timedelta(days=i) for i in range(n)]

    for ticker, (p0, drift, vol, roe, nm, nde, cagr) in _SPECS.items():
        a = db.scalar(select(Asset).where(Asset.ticker == ticker))
        assert a is not None, ticker
        px = p0
        for d in days:
            px *= 1 + drift + rng.normal(0, vol)
            db.add(
                AssetPriceHistory(
                    asset_id=a.id,
                    date=d,
                    open=px,
                    high=px,
                    low=px,
                    close=px,
                    adj_close=round(px, 4),
                    volume=1e6,
                    source_id=yahoo,
                    fetched_at=FETCHED,
                )
            )
        db.add(
            AssetPriceLatest(
                asset_id=a.id,
                ref_date=days[-1],
                price=round(px, 4),
                change_pct=0.0,
                source_id=yahoo,
                source_key="yahoo_finance",
                fetched_at=FETCHED,
                stale=False,
            )
        )
        db.add(
            CompanyFundamentals(
                asset_id=a.id,
                source_key="fundamentus",
                source_id=fund_sid,
                ref_date=date(2026, 6, 30),
                fetched_at=FETCHED,
                confidence="medium",
                roe=roe,
                net_margin=nm,
                net_debt_ebitda=nde,
                revenue_cagr_5y=cagr,
                roic=roe * 0.7,
                current_ratio=1.7,
                pl=12.0,
                pvp=2.0,
                market_cap=1e11,
                revenue_ttm=5e10,
                net_income_ttm=nm * 5e10,
            )
        )

    upsert_indicator_history(
        db,
        code="CDI_DAILY",
        name="CDI",
        unit="% a.d.",
        category="rate",
        points=[(d, 0.045) for d in days],
        source_id=source_id_by_key(db, "bacen_sgs"),
        fetched_at=FETCHED,
    )
    db.commit()
    compute_fundamental_scores(db)
    db.commit()
    return db


def test_sync_creates_and_rebalances_benchmark_portfolio(long_universe):
    db = long_universe
    assert get_benchmark_portfolio(db) is None

    portfolio, result = sync_optimal_benchmark(db)

    assert result.data_ok is True
    assert result.lookback_days >= MIN_LOOKBACK_DAYS
    assert portfolio.is_model_benchmark is True
    assert len(portfolio.positions) == result.n_holdings
    total_value = sum(p.quantity * p.avg_price for p in portfolio.positions)
    assert abs(total_value - 100_000.0) < 1.0


def test_sync_is_idempotent_and_reuses_the_same_portfolio(long_universe):
    db = long_universe
    p1, _ = sync_optimal_benchmark(db)
    p2, _ = sync_optimal_benchmark(db)
    assert p1.id == p2.id
    n = db.scalar(select(Portfolio.id).where(Portfolio.is_model_benchmark.is_(True)))
    assert n == p1.id


def test_sync_skips_rebalance_below_two_year_floor(universe):  # noqa: F811
    """~320 pregões (ver test_model_portfolio.universe) fica abaixo do piso de ~2
    anos — a carteira-referência é criada mas sem posições, nunca rebalanceada
    com um histórico mais curto do que o pedido."""
    portfolio, result = sync_optimal_benchmark(universe)
    assert portfolio.is_model_benchmark is True
    if result.data_ok:
        assert result.lookback_days < MIN_LOOKBACK_DAYS
        assert len(portfolio.positions) == 0


def test_api_sync_and_get_benchmark(client, long_universe):
    assert client.get("/model-portfolios/optimal/benchmark").status_code == 404

    r = client.post("/model-portfolios/optimal/sync-benchmark")
    assert r.status_code == 200
    body = r.json()
    assert body["is_model_benchmark"] is True
    assert body["n_assets"] >= 10

    r2 = client.get("/model-portfolios/optimal/benchmark")
    assert r2.status_code == 200
    assert r2.json()["id"] == body["id"]
