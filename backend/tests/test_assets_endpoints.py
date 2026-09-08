from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.models import Asset, AssetPriceLatest
from app.services.assets import seed_assets
from app.services.data_sources import source_id_by_key

FETCHED = datetime(2026, 9, 5, 21, 0, tzinfo=UTC)


@pytest.fixture
def universe(db):
    seed_assets(db)
    yahoo = source_id_by_key(db, "yahoo_finance")
    prices = {
        "PETR4": (38.0, 2.5, 5.0e7, 5.2e11),
        "VALE3": (61.0, -1.8, 4.0e7, 2.8e11),
        "ITUB4": (33.0, 0.4, 3.0e7, 3.1e11),
        "WEGE3": (52.0, 3.9, 1.0e7, 2.2e11),
        "MGLU3": (12.0, -6.0, 8.0e7, 8.0e9),
    }
    for ticker, (price, chg, vol, mcap) in prices.items():
        a = db.scalar(select(Asset).where(Asset.ticker == ticker))
        db.add(
            AssetPriceLatest(
                asset_id=a.id, ref_date=date(2026, 9, 5), price=price, change_abs=1.0,
                change_pct=chg, volume=vol, market_cap=mcap, week52_high=price * 1.3,
                week52_low=price * 0.7, source_id=yahoo, source_key="yahoo_finance",
                fetched_at=FETCHED, stale=False,
            )
        )
    db.commit()


def test_list_assets_filter_and_sort(client, universe):
    body = client.get("/assets?type=STOCK&sort=change_pct&order=desc&limit=3").json()
    assert body["count"] == 3
    changes = [i["change_pct"] for i in body["items"]]
    assert changes == sorted(changes, reverse=True)
    assert body["items"][0]["ticker"] == "WEGE3"
    assert body["total"] >= 5


def test_list_assets_search_and_envelope(client, universe):
    body = client.get("/assets?q=petr").json()
    tickers = {i["ticker"] for i in body["items"]}
    assert "PETR4" in tickers and "PETR3" in tickers
    petr4 = next(i for i in body["items"] if i["ticker"] == "PETR4")
    assert petr4["price"] == 38.0
    assert petr4["source"]["key"] == "yahoo_finance"
    assert petr4["sector"] == "Petróleo e Gás"
    # PETR3 sem preço injetado -> campos nulos, nunca inventados
    petr3 = next(i for i in body["items"] if i["ticker"] == "PETR3")
    assert petr3["price"] is None


def test_asset_detail_404(client, universe):
    assert client.get("/assets/ZZZZ9").status_code == 404


def test_movers(client, universe):
    m = client.get("/market/movers?limit=2").json()
    assert m["as_of"] == "2026-09-05"
    assert [g["ticker"] for g in m["gainers"]] == ["WEGE3", "PETR4"]
    assert m["losers"][0]["ticker"] == "MGLU3"
    assert m["most_active"][0]["ticker"] == "MGLU3"


def test_market_map_nodes(client, universe):
    mp = client.get("/market/map").json()
    assert mp["has_market_cap"] is True
    tickers = {n["ticker"] for n in mp["nodes"]}
    assert {"PETR4", "VALE3", "ITUB4", "WEGE3", "MGLU3"} <= tickers
    node = next(n for n in mp["nodes"] if n["ticker"] == "PETR4")
    assert node["market_cap"] == 5.2e11
    assert node["change_pct"] == 2.5
