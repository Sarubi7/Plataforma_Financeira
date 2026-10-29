from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Asset, AssetPriceHistory, AssetPriceLatest
from app.services.assets import seed_assets
from app.services.data_sources import source_id_by_key

FETCHED = datetime(2026, 9, 8, tzinfo=UTC)


@pytest.fixture
def market(db):
    seed_assets(db)
    yahoo = source_id_by_key(db, "yahoo_finance")
    # termina hoje: a API só olha os últimos 60 dias corridos a partir de date.today()
    days = [date.today() - timedelta(days=44 - i) for i in range(45)]
    # ITUB4 sobe forte na última semana; VIVT3 estável
    for ticker, path in {
        "ITUB4": [30 + i * 0.05 for i in range(40)] + [32, 33, 34, 35, 36],
        "VIVT3": [28 + (0.02 if i % 2 else -0.02) for i in range(45)],
    }.items():
        a = db.scalar(select(Asset).where(Asset.ticker == ticker))
        for d, px in zip(days, path, strict=False):
            db.add(
                AssetPriceHistory(
                    asset_id=a.id, date=d, open=px, high=px, low=px, close=round(px, 2),
                    adj_close=round(px, 2), volume=1e6, source_id=yahoo, fetched_at=FETCHED,
                )
            )
        db.add(
            AssetPriceLatest(
                asset_id=a.id, ref_date=days[-1], price=round(path[-1], 2), change_pct=1.0,
                source_id=yahoo, source_key="yahoo_finance", fetched_at=FETCHED, stale=False,
            )
        )
    db.commit()


def test_watchlist_crud(client, market):
    w = client.post("/watchlists", json={"name": "Estudar"}).json()
    wid = w["id"]
    assert w["n_items"] == 0

    d = client.put(f"/watchlists/{wid}/items", json={"ticker": "ITUB4", "note": "banco"}).json()
    assert d["n_items"] == 1
    assert d["items"][0]["ticker"] == "ITUB4"
    assert d["items"][0]["note"] == "banco"
    assert d["items"][0]["price"] is not None
    assert d["items"][0]["change_week_pct"] is not None

    client.put(f"/watchlists/{wid}/items", json={"ticker": "VIVT3"})
    assert client.get(f"/watchlists/{wid}").json()["n_items"] == 2

    # ativo repetido só atualiza a nota
    client.put(f"/watchlists/{wid}/items", json={"ticker": "ITUB4", "note": "atualizada"})
    d = client.get(f"/watchlists/{wid}").json()
    assert d["n_items"] == 2
    assert next(i for i in d["items"] if i["ticker"] == "ITUB4")["note"] == "atualizada"

    client.delete(f"/watchlists/{wid}/items/VIVT3")
    assert client.get(f"/watchlists/{wid}").json()["n_items"] == 1

    client.delete(f"/watchlists/{wid}")
    assert client.get(f"/watchlists/{wid}").status_code == 404


def test_add_unknown_ticker_rejected(client, market):
    wid = client.post("/watchlists", json={"name": "X"}).json()["id"]
    assert client.put(f"/watchlists/{wid}/items", json={"ticker": "ZZZZ9"}).status_code == 400


def test_movements_flags_big_weekly_move(client, market):
    wid = client.post("/watchlists", json={"name": "M"}).json()["id"]
    client.put(f"/watchlists/{wid}/items", json={"ticker": "ITUB4"})
    client.put(f"/watchlists/{wid}/items", json={"ticker": "VIVT3"})
    mv = client.get("/watchlists/movements/recent").json()
    tickers = {m["ticker"] for m in mv["movements"]}
    assert "ITUB4" in tickers  # subiu > 5% na semana
    assert "VIVT3" not in tickers  # estável
    assert mv["threshold_pct"] == 5.0
