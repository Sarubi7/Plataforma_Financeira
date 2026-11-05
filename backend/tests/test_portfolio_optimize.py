"""Otimização de pesos de uma carteira existente (máx. Sharpe) — Fase 16."""

from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
from sqlalchemy import select

from app.ingestion._common import upsert_indicator_history
from app.models import Asset, AssetPriceHistory, AssetPriceLatest
from app.services.assets import seed_assets
from app.services.data_sources import source_id_by_key

FETCHED = datetime(2026, 9, 8, tzinfo=UTC)

# ticker -> (preço inicial, drift diário, vol diária) — deliberadamente bem diferentes
# entre si para que o peso igual (quantidades arbitrárias) NÃO seja o ótimo de Sharpe.
_SPECS = {
    "PETR4": (30.0, 0.0010, 0.028),
    "VALE3": (60.0, 0.0001, 0.022),
    "ITUB4": (28.0, 0.0006, 0.012),
    "WEGE3": (40.0, 0.0002, 0.030),
}


@pytest.fixture
def prices(db):
    seed_assets(db)
    yahoo = source_id_by_key(db, "yahoo_finance")
    rng = np.random.default_rng(11)
    n = 300
    days = [date(2026, 1, 2) + timedelta(days=i) for i in range(n)]

    for ticker, (p0, drift, vol) in _SPECS.items():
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
    upsert_indicator_history(
        db, code="CDI_DAILY", name="CDI", unit="% a.d.", category="rate",
        points=[(d, 0.045) for d in days],
        source_id=source_id_by_key(db, "bacen_sgs"), fetched_at=FETCHED,
    )
    db.commit()


def _portfolio(client, holdings: list[tuple[str, float]]) -> int:
    pid = client.post("/portfolios", json={"name": "Teste otimização"}).json()["id"]
    for ticker, qty in holdings:
        r = client.put(f"/portfolios/{pid}/positions", json={"ticker": ticker, "quantity": qty})
        assert r.status_code == 200
    return pid


def test_optimize_preview_improves_sharpe(client, prices):
    pid = _portfolio(client, [("PETR4", 100), ("VALE3", 100), ("ITUB4", 100), ("WEGE3", 100)])
    r = client.get(f"/portfolios/{pid}/optimize")
    assert r.status_code == 200
    out = r.json()

    assert out["data_ok"] is True
    assert out["n_included"] == 4
    assert len(out["holdings"]) == 4
    assert out["optimized_sharpe"] >= out["current_sharpe"]

    total_target = sum(h["target_value"] for h in out["holdings"])
    assert total_target == pytest.approx(out["capital_considered"], rel=1e-3)

    weights = [h["target_weight_pct"] for h in out["holdings"]]
    assert sum(weights) == pytest.approx(100.0, abs=0.5)
    assert out["methodology"]


def test_optimize_apply_preserves_capital_and_raises_sharpe(client, prices):
    pid = _portfolio(client, [("PETR4", 100), ("VALE3", 100), ("ITUB4", 100), ("WEGE3", 100)])
    before = client.get(f"/portfolios/{pid}").json()
    capital_before = before["total_value"]

    applied = client.post(f"/portfolios/{pid}/optimize/apply")
    assert applied.status_code == 200
    after = applied.json()

    assert after["total_value"] == pytest.approx(capital_before, rel=1e-3)
    assert {p["ticker"] for p in after["positions"]} == {"PETR4", "VALE3", "ITUB4", "WEGE3"}

    risk_after = client.get(f"/portfolios/{pid}/risk").json()
    assert risk_after["sharpe"] is not None


def test_optimize_needs_at_least_two_assets(client, prices):
    pid = _portfolio(client, [("PETR4", 100)])
    r = client.get(f"/portfolios/{pid}/optimize")
    out = r.json()
    assert out["data_ok"] is False
    assert out["note"]

    applied = client.post(f"/portfolios/{pid}/optimize/apply")
    assert applied.status_code == 400
