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
    rng = np.random.default_rng(42)
    n = 300
    days = [date(2026, 1, 2) + timedelta(days=i) for i in range(n)]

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
    ibov_pts = []
    for d in days:
        ibov *= 1 + 0.0003 + rng.normal(0, 0.012)
        ibov_pts.append((d, ibov))
    upsert_indicator_history(
        db, code="IBOV", name="Ibovespa", unit="pts", category="index",
        points=ibov_pts, source_id=yahoo, fetched_at=FETCHED,
    )
    upsert_indicator_history(
        db, code="CDI_DAILY", name="CDI", unit="% a.d.", category="rate",
        points=[(d, 0.052) for d in days],
        source_id=source_id_by_key(db, "bacen_sgs"), fetched_at=FETCHED,
    )
    db.commit()


def _portfolio(client) -> int:
    pid = client.post("/portfolios", json={"name": "R"}).json()["id"]
    for tk, q in [("PETR4", 400), ("VALE3", 300), ("ITUB4", 600), ("WEGE3", 250), ("BBAS3", 500), ("EGIE3", 400)]:
        client.put(f"/portfolios/{pid}/positions", json={"ticker": tk, "quantity": q, "avg_price": 20.0})
    return pid


def test_full_risk_summary(client, market):
    pid = _portfolio(client)
    r = client.get(f"/portfolios/{pid}/risk").json()

    assert r["data_sufficient"] is True
    assert r["n_analyzed"] == 6
    assert 0 < r["volatility_annual_pct"] < 60
    assert r["risk_free_annual_pct"] is not None
    assert r["risk_free_label"] == "CDI"
    assert r["sharpe"] is not None
    assert r["beta"] is not None
    assert r["max_drawdown_pct"] <= 0
    assert len(r["underwater"]) > 10
    assert r["drawdown_peak"] is not None

    c = r["concentration"]
    assert 0 < c["hhi"] <= 1
    assert abs(sum(s["weight"] for s in c["by_sector"]) - 100) < 0.2

    corr = r["correlation"]
    assert corr["tickers"] == ["PETR4", "VALE3", "ITUB4", "WEGE3", "BBAS3", "EGIE3"]
    assert len(corr["matrix"]) == 6 and corr["matrix"][0][0] == 1.0

    assert 0 <= r["diversification"]["score"] <= 100
    assert len(r["diversification"]["components"]) == 4
    assert r["risk_score"]["band"] in ("Baixo", "Moderado", "Alto")
    assert abs(sum(x["risk_contribution"] for x in r["contributions"]) - 100) < 1


def test_insufficient_history(client, db):
    seed_assets(db)
    pid = client.post("/portfolios", json={"name": "Vazia"}).json()["id"]
    client.put(f"/portfolios/{pid}/positions", json={"ticker": "PETR4", "quantity": 10})
    r = client.get(f"/portfolios/{pid}/risk").json()
    assert r["data_sufficient"] is False
    assert "insuficiente" in (r["note"] or "").lower()
    assert r["volatility_annual_pct"] is None


def test_concentration_alert(client, market):
    pid = client.post("/portfolios", json={"name": "Concentrada"}).json()["id"]
    client.put(f"/portfolios/{pid}/positions", json={"ticker": "PETR4", "quantity": 1000, "avg_price": 20})
    client.put(f"/portfolios/{pid}/positions", json={"ticker": "VALE3", "quantity": 10, "avg_price": 20})
    r = client.get(f"/portfolios/{pid}/risk").json()
    titles = {a["title"] for a in r["alerts"]}
    assert "Concentração elevada" in titles
