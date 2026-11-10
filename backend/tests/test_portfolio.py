from datetime import UTC, date, datetime, timedelta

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
    start = date(2026, 3, 2)
    days = [start + timedelta(days=i) for i in range(190)]

    prices = {"PETR4": (30.0, 0.0006), "VALE3": (60.0, 0.0003), "WEGE3": (40.0, 0.0009)}
    for ticker, (p0, drift) in prices.items():
        a = db.scalar(select(Asset).where(Asset.ticker == ticker))
        for i, d in enumerate(days):
            px = round(p0 * (1 + drift) ** i, 4)
            db.add(
                AssetPriceHistory(
                    asset_id=a.id, date=d, open=px, high=px, low=px, close=px,
                    adj_close=px, volume=1e6, source_id=yahoo, fetched_at=FETCHED,
                )
            )
        last = round(p0 * (1 + drift) ** (len(days) - 1), 4)
        db.add(
            AssetPriceLatest(
                asset_id=a.id, ref_date=days[-1], price=last, change_pct=0.1,
                source_id=yahoo, source_key="yahoo_finance", fetched_at=FETCHED, stale=False,
            )
        )

    upsert_indicator_history(
        db, code="IBOV", name="Ibovespa", unit="pts", category="index",
        points=[(d, 130000 * (1.0002**i)) for i, d in enumerate(days)],
        source_id=yahoo, fetched_at=FETCHED,
    )
    upsert_indicator_history(
        db, code="CDI_DAILY", name="CDI", unit="% a.d.", category="rate",
        points=[(d, 0.05) for d in days],
        source_id=source_id_by_key(db, "bacen_sgs"), fetched_at=FETCHED,
    )
    db.commit()


def _make(client) -> int:
    pid = client.post("/portfolios", json={"name": "Teste"}).json()["id"]
    for tk, q, ap in [("PETR4", 100, 28.0), ("VALE3", 50, 62.0), ("WEGE3", 200, 41.0)]:
        r = client.put(f"/portfolios/{pid}/positions", json={"ticker": tk, "quantity": q, "avg_price": ap})
        assert r.status_code == 200
    return pid


def test_crud_and_summary(client, market):
    pid = _make(client)
    s = client.get(f"/portfolios/{pid}").json()
    assert s["n_assets"] == 3 and s["n_priced"] == 3
    assert s["total_cost"] == pytest.approx(100 * 28 + 50 * 62 + 200 * 41)
    petr = next(p for p in s["positions"] if p["ticker"] == "PETR4")
    assert petr["value"] == pytest.approx(petr["price"] * 100)
    assert abs(sum(p["weight"] for p in s["positions"]) - 100) < 0.1

    # editar quantidade
    client.put(f"/portfolios/{pid}/positions", json={"ticker": "PETR4", "quantity": 150})
    s2 = client.get(f"/portfolios/{pid}").json()
    assert next(p for p in s2["positions"] if p["ticker"] == "PETR4")["quantity"] == 150

    # remover
    client.delete(f"/portfolios/{pid}/positions/VALE3")
    assert client.get(f"/portfolios/{pid}").json()["n_assets"] == 2


def test_bulk_update_positions_fills_missing_avg_price(client, market):
    pid = client.post("/portfolios", json={"name": "Teste bulk"}).json()["id"]
    for tk, q in [("PETR4", 100), ("VALE3", 50), ("WEGE3", 200)]:
        r = client.put(f"/portfolios/{pid}/positions", json={"ticker": tk, "quantity": q})
        assert r.status_code == 200

    s = client.get(f"/portfolios/{pid}").json()
    assert all(p["avg_price"] is None for p in s["positions"])
    assert all(p["result_abs"] is None for p in s["positions"])

    r = client.put(
        f"/portfolios/{pid}/positions/bulk",
        json={
            "items": [
                {"ticker": "PETR4", "avg_price": 28.0},
                {"ticker": "VALE3", "avg_price": 62.0},
                {"ticker": "NAOEXISTE", "avg_price": 10.0},
            ]
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["updated"] == 2
    assert body["not_found"] == ["NAOEXISTE"]

    positions = {p["ticker"]: p for p in body["portfolio"]["positions"]}
    assert positions["PETR4"]["avg_price"] == 28.0
    assert positions["PETR4"]["result_abs"] is not None
    assert positions["VALE3"]["avg_price"] == 62.0
    assert positions["WEGE3"]["avg_price"] is None  # não incluído no lote — intacto
    assert positions["WEGE3"]["quantity"] == 200  # quantidade preservada


def test_bulk_update_positions_can_also_update_quantity(client, market):
    pid = _make(client)
    r = client.put(
        f"/portfolios/{pid}/positions/bulk",
        json={"items": [{"ticker": "PETR4", "quantity": 150}]},
    )
    assert r.status_code == 200
    positions = {p["ticker"]: p for p in r.json()["portfolio"]["positions"]}
    assert positions["PETR4"]["quantity"] == 150
    assert positions["PETR4"]["avg_price"] == 28.0  # preço médio preservado


def test_default_portfolio(client, market):
    assert client.get("/portfolios/default").status_code == 404
    pid = _make(client)
    d = client.get("/portfolios/default").json()
    assert d["id"] == pid and d["is_default"] is True


def test_composition_groups_by_sector(client, market):
    pid = _make(client)
    comp = client.get(f"/portfolios/{pid}/composition").json()
    labels = {s["label"] for s in comp["by_sector"]}
    assert "Petróleo e Gás" in labels
    assert abs(sum(s["weight"] for s in comp["by_sector"]) - 100) < 0.1
    assert len(comp["by_asset"]) == 3


def test_performance_vs_benchmarks(client, market):
    pid = _make(client)
    perf = client.get(f"/portfolios/{pid}/performance?period=3M").json()
    assert len(perf["points"]) > 20
    assert perf["points"][0]["portfolio"] == 100.0
    assert perf["points"][0]["ibov"] == 100.0
    assert perf["points"][0]["cdi"] == pytest.approx(100.0)
    # carteira sobe (drift positivo)
    assert perf["points"][-1]["portfolio"] > 100
    # CDI 0,05%/dia acumula ~ (1.0005)^63 ~ 103 em 3 meses
    assert 102 < perf["points"][-1]["cdi"] < 104


def test_position_rejects_unknown_ticker(client, market):
    pid = client.post("/portfolios", json={"name": "X"}).json()["id"]
    r = client.put(f"/portfolios/{pid}/positions", json={"ticker": "ZZZZ9", "quantity": 1})
    assert r.status_code == 400
