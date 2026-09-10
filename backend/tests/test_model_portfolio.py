"""Carteira Quantitativa Ótima (Fase 7)."""

from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
from sqlalchemy import select

from app.engines.model_portfolio import build_optimal_portfolio
from app.engines.scoring import compute_fundamental_scores
from app.ingestion._common import upsert_indicator_history
from app.models import Asset, AssetPriceHistory, AssetPriceLatest, CompanyFundamentals
from app.services.assets import seed_assets
from app.services.data_sources import source_id_by_key

FETCHED = datetime(2026, 9, 8, tzinfo=UTC)

# ticker -> (preco0, drift diário, vol diária, roe, net_margin, net_debt_ebitda, cagr)
_SPECS = {
    "PETR4": (30.0, 0.0004, 0.020, 0.24, 0.22, 0.9, 0.05),
    "VALE3": (60.0, 0.0003, 0.019, 0.22, 0.28, 0.6, 0.03),
    "ITUB4": (28.0, 0.0005, 0.013, 0.20, 0.30, None, 0.09),
    "WEGE3": (40.0, 0.0007, 0.016, 0.33, 0.17, -0.4, 0.11),
    "BBAS3": (24.0, 0.0004, 0.015, 0.18, 0.28, None, 0.07),
    "EGIE3": (38.0, 0.0002, 0.011, 0.24, 0.20, 1.8, 0.06),
    "TAEE11": (36.0, 0.0002, 0.010, 0.19, 0.45, 2.1, 0.04),
    "PSSA3": (44.0, 0.0004, 0.014, 0.19, 0.12, 0.2, 0.10),
    "FLRY3": (16.0, 0.0003, 0.017, 0.14, 0.09, 1.9, 0.12),
    "PRIO3": (42.0, 0.0006, 0.028, 0.30, 0.35, 0.7, 0.25),
    "DIRR3": (28.0, 0.0005, 0.021, 0.37, 0.20, 0.45, 0.25),
    "SBSP3": (70.0, 0.0003, 0.015, 0.13, 0.18, 1.6, 0.05),
}


@pytest.fixture
def universe(db):
    seed_assets(db)
    yahoo = source_id_by_key(db, "yahoo_finance")
    fund_sid = source_id_by_key(db, "fundamentus")
    rng = np.random.default_rng(7)
    n = 320
    days = [date(2025, 1, 2) + timedelta(days=i) for i in range(n)]

    for ticker, (p0, drift, vol, roe, nm, nde, cagr) in _SPECS.items():
        a = db.scalar(select(Asset).where(Asset.ticker == ticker))
        assert a is not None, ticker
        px = p0
        for d in days:
            px *= 1 + drift + rng.normal(0, vol)
            db.add(
                AssetPriceHistory(
                    asset_id=a.id, date=d, open=px, high=px, low=px, close=px,
                    adj_close=round(px, 4), volume=1e6, source_id=yahoo, fetched_at=FETCHED,
                )
            )
        db.add(
            AssetPriceLatest(
                asset_id=a.id, ref_date=days[-1], price=round(px, 4), change_pct=0.0,
                source_id=yahoo, source_key="yahoo_finance", fetched_at=FETCHED, stale=False,
            )
        )
        db.add(
            CompanyFundamentals(
                asset_id=a.id, source_key="fundamentus", source_id=fund_sid,
                ref_date=date(2026, 6, 30), fetched_at=FETCHED, confidence="medium",
                roe=roe, net_margin=nm, net_debt_ebitda=nde, revenue_cagr_5y=cagr,
                roic=roe * 0.7, current_ratio=1.7, pl=12.0, pvp=2.0,
                market_cap=1e11, revenue_ttm=5e10, net_income_ttm=nm * 5e10,
            )
        )

    upsert_indicator_history(
        db, code="CDI_DAILY", name="CDI", unit="% a.d.", category="rate",
        points=[(d, 0.045) for d in days],
        source_id=source_id_by_key(db, "bacen_sgs"), fetched_at=FETCHED,
    )
    db.commit()
    compute_fundamental_scores(db)
    db.commit()
    return db


def test_optimal_portfolio_shape(universe):
    r = build_optimal_portfolio(universe, target_count=12, lookback_days=252)

    assert r.data_ok is True
    assert 10 <= r.n_holdings <= 15
    assert abs(sum(h.weight_pct for h in r.holdings) - 100) < 0.5
    assert all(h.weight_pct <= 15.0 + 1e-6 for h in r.holdings)
    assert all(h.weight_pct >= 3.0 - 0.2 for h in r.holdings)  # piso de diversificação
    # setor respeita o teto de 30%
    assert all(s["weight_pct"] <= 30.0 + 0.5 for s in r.sector_weights)
    assert r.expected_volatility_pct > 0
    assert r.methodology_version


def test_optimal_beats_equal_weight_on_sharpe(universe):
    r = build_optimal_portfolio(universe, target_count=12, lookback_days=252)
    by_label = {c.label: c for c in r.comparison}
    assert r.expected_sharpe >= by_label["Peso igual"].sharpe - 1e-9


def test_insufficient_universe_is_honest(db):
    seed_assets(db)  # sem preços nem fundamentos
    r = build_optimal_portfolio(db, target_count=12, lookback_days=252)
    assert r.data_ok is False
    assert r.n_holdings == 0
    assert r.note


def test_endpoint_and_apply(client, universe):
    resp = client.get("/model-portfolios/optimal?assets=12&lookback=252")
    assert resp.status_code == 200
    body = resp.json()
    assert body["data_ok"] is True
    assert len(body["holdings"]) == body["n_holdings"]

    applied = client.post(
        "/model-portfolios/optimal/apply",
        json={"name": "Quant", "amount": 100000, "assets": 12, "lookback": 252},
    )
    assert applied.status_code == 201
    js = applied.json()
    assert js["n_assets"] >= 8
    assert js["total_value"] > 0
