"""Comparação lado a lado de carteiras (resultado + risco)."""

from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
from sqlalchemy import select

from app.ingestion._common import upsert_indicator_history
from app.models import Asset, AssetPriceHistory, AssetPriceLatest
from app.services.assets import seed_assets
from app.services.data_sources import source_id_by_key

FETCHED = datetime(2026, 9, 8, tzinfo=UTC)


@pytest.fixture
def market(db):
    seed_assets(db)
    yahoo = source_id_by_key(db, "yahoo_finance")
    rng = np.random.default_rng(11)
    n = 320
    today = date.today()
    days = [today - timedelta(days=n - 1 - i) for i in range(n)]  # termina hoje

    specs = {
        "PETR4": (30.0, 0.0004, 0.020),
        "VALE3": (60.0, 0.0002, 0.018),
        "ITUB4": (28.0, 0.0005, 0.014),
        "WEGE3": (40.0, 0.0007, 0.016),
        "BBAS3": (24.0, 0.0003, 0.015),
        "EGIE3": (38.0, 0.0001, 0.011),
    }
    for ticker, (p0, drift, vol) in specs.items():
        a = db.scalar(select(Asset).where(Asset.ticker == ticker))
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
                asset_id=a.id, ref_date=days[-1], price=round(px, 4), change_pct=0.1,
                source_id=yahoo, source_key="yahoo_finance", fetched_at=FETCHED, stale=False,
            )
        )

    ibov = 130000.0
    pts = []
    for d in days:
        ibov *= 1 + 0.0003 + rng.normal(0, 0.012)
        pts.append((d, ibov))
    upsert_indicator_history(
        db, code="IBOV", name="Ibovespa", unit="pts", category="index",
        points=pts, source_id=yahoo, fetched_at=FETCHED,
    )
    upsert_indicator_history(
        db, code="CDI_DAILY", name="CDI", unit="% a.d.", category="rate",
        points=[(d, 0.052) for d in days],
        source_id=source_id_by_key(db, "bacen_sgs"), fetched_at=FETCHED,
    )
    db.commit()


def _make(client, name, positions):
    pid = client.post("/portfolios", json={"name": name}).json()["id"]
    for tk, q in positions:
        client.put(
            f"/portfolios/{pid}/positions", json={"ticker": tk, "quantity": q, "avg_price": 20.0}
        )
    return pid


@pytest.fixture
def two(client, market):
    a = _make(client, "Dividendos", [("EGIE3", 500), ("BBAS3", 600), ("ITUB4", 400)])
    b = _make(client, "Crescimento", [("WEGE3", 300), ("PETR4", 500), ("ITUB4", 400)])
    return a, b


def test_compare_returns_risk_and_result_per_portfolio(client, two):
    a, b = two
    r = client.get(f"/portfolios/compare?ids={a},{b}&window=252")
    assert r.status_code == 200
    j = r.json()

    assert [i["id"] for i in j["items"]] == [a, b]
    for it in j["items"]:
        assert it["data_sufficient"] is True
        assert it["volatility_annual_pct"] > 0
        assert it["sharpe"] is not None
        assert it["max_drawdown_pct"] <= 0
        assert it["period_return_pct"] is not None
        assert it["n_assets"] == 3
        assert 0 < it["hhi"] <= 1
        assert len(it["top_holdings"]) == 3
    assert j["benchmarks"]["ibov_pct"] is not None
    assert j["benchmarks"]["cdi_pct"] is not None
    assert j["period"] == "1Y"


def test_series_is_aligned_and_rebased_to_100(client, two):
    a, b = two
    j = client.get(f"/portfolios/compare?ids={a},{b}&window=126").json()
    assert j["common_start"] == j["series"][0]["date"]
    first = j["series"][0]
    for key in (f"p{a}", f"p{b}", "ibov", "cdi"):
        assert first[key] == 100.0  # mesma base na data inicial comum
    # retorno do período = último / primeiro da série
    last = j["series"][-1]
    it = next(i for i in j["items"] if i["id"] == a)
    assert it["period_return_pct"] == pytest.approx(last[f"p{a}"] - 100, abs=0.02)


def test_overlap_and_correlation_matrices(client, two):
    a, b = two
    j = client.get(f"/portfolios/compare?ids={a},{b}").json()
    ov = j["overlap"]["matrix"]
    assert ov[0][0] == pytest.approx(100, abs=0.2)  # carteira com ela mesma
    assert ov[0][1] == pytest.approx(ov[1][0], abs=0.2)  # simétrica
    assert 0 < ov[0][1] < 100  # compartilham ITUB4, mas não tudo
    corr = j["correlation"]["matrix"]
    assert corr[0][0] == pytest.approx(1.0, abs=0.01)
    assert -1 <= corr[0][1] <= 1


def test_empty_portfolio_is_flagged_not_fatal(client, two):
    a, _ = two
    empty = client.post("/portfolios", json={"name": "Vazia"}).json()["id"]
    j = client.get(f"/portfolios/compare?ids={a},{empty}").json()
    flagged = next(i for i in j["items"] if i["id"] == empty)
    assert flagged["data_sufficient"] is False
    assert flagged["note"]
    assert flagged["volatility_annual_pct"] is None
    assert f"p{empty}" not in (j["series"][0] if j["series"] else {})


def test_compare_validation(client, two):
    a, b = two
    assert client.get(f"/portfolios/compare?ids={a}").status_code == 400
    assert client.get(f"/portfolios/compare?ids={a},{a}").status_code == 400  # dedup -> 1
    assert client.get(f"/portfolios/compare?ids={a},{b}&window=100").status_code == 400
    assert client.get(f"/portfolios/compare?ids={a},9999").status_code == 404
    assert client.get("/portfolios/compare?ids=a,b").status_code == 400
