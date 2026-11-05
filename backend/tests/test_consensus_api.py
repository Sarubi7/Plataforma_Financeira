"""Testes dos endpoints de consenso de mercado (/companies/{ticker}/consensus,
/consensus/ranking, /consensus/summary)."""

from __future__ import annotations

from datetime import date

from app.models import Asset, AssetPriceLatest, CompanyFundamentals
from app.models.base import utcnow


def _seed_consensus_row(
    db,
    *,
    ticker: str,
    discount: float,
    n_analysts: int,
    reliability: str,
    median_discount: float | None = None,
):
    from app.models import AnalystConsensus

    asset = Asset(ticker=ticker, yahoo_symbol=f"{ticker}.SA", name=f"{ticker} SA", type="STOCK")
    db.add(asset)
    db.flush()
    db.add(
        AssetPriceLatest(asset_id=asset.id, ref_date=date.today(), price=50.0, fetched_at=utcnow())
    )
    db.add(
        CompanyFundamentals(
            asset_id=asset.id,
            source_key="internal_calc",
            fetched_at=utcnow(),
            fundamental_score=70.0,
            market_cap=2_000_000_000.0,
        )
    )
    md = median_discount if median_discount is not None else discount
    db.add(
        AnalystConsensus(
            asset_id=asset.id,
            as_of=date.today(),
            computed_at=utcnow(),
            price_at_calc=50.0,
            target_mean=50.0 * (1 + discount / 100),
            target_median=50.0 * (1 + md / 100),
            n_analysts=n_analysts,
            discount_vs_mean_pct=discount,
            discount_vs_median_pct=md,
            discount_band="Desconto moderado",
            reliability=reliability,
        )
    )
    db.commit()
    return asset


def test_consensus_ranking_filters_and_sorts(client, db):
    _seed_consensus_row(db, ticker="AAAA3", discount=35.0, n_analysts=10, reliability="alta")
    _seed_consensus_row(db, ticker="BBBB3", discount=15.0, n_analysts=2, reliability="insuficiente")

    r = client.get("/consensus/ranking")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert body["items"][0]["ticker"] == "AAAA3"  # maior desconto primeiro

    r2 = client.get("/consensus/ranking?min_analysts=5")
    assert r2.json()["total"] == 1
    assert r2.json()["items"][0]["ticker"] == "AAAA3"

    r3 = client.get("/consensus/ranking?min_reliability=alta")
    assert r3.json()["total"] == 1


def test_consensus_ranking_sort_by_median_does_not_500(client, db):
    """Regressão: discount_vs_median_pct faltava no schema de resposta e
    quebrava o sort com 500 (AttributeError)."""
    _seed_consensus_row(
        db, ticker="AAAA3", discount=35.0, n_analysts=10, reliability="alta", median_discount=10.0
    )
    _seed_consensus_row(
        db, ticker="BBBB3", discount=15.0, n_analysts=10, reliability="alta", median_discount=40.0
    )

    r = client.get("/consensus/ranking?sort=discount_vs_median_pct")
    assert r.status_code == 200
    items = r.json()["items"]
    assert items[0]["ticker"] == "BBBB3"  # maior desconto de mediana primeiro
    assert items[0]["discount_vs_median_pct"] == 40.0


def test_consensus_ranking_order_asc_desc(client, db):
    _seed_consensus_row(db, ticker="AAAA3", discount=35.0, n_analysts=10, reliability="alta")
    _seed_consensus_row(db, ticker="BBBB3", discount=15.0, n_analysts=10, reliability="alta")

    desc = client.get("/consensus/ranking?order=desc").json()["items"]
    assert [i["ticker"] for i in desc] == ["AAAA3", "BBBB3"]

    asc = client.get("/consensus/ranking?order=asc").json()["items"]
    assert [i["ticker"] for i in asc] == ["BBBB3", "AAAA3"]


def test_consensus_ranking_search_by_ticker_or_name(db, client):
    _seed_consensus_row(db, ticker="BBDC4", discount=20.0, n_analysts=10, reliability="alta")
    _seed_consensus_row(db, ticker="BBAS3", discount=10.0, n_analysts=10, reliability="alta")

    r = client.get("/consensus/ranking?search=bbdc")
    assert r.status_code == 200
    items = r.json()["items"]
    assert [i["ticker"] for i in items] == ["BBDC4"]

    r2 = client.get("/consensus/ranking?search=BBAS3")
    assert [i["ticker"] for i in r2.json()["items"]] == ["BBAS3"]

    r3 = client.get("/consensus/ranking?search=zzzz")
    assert r3.json()["total"] == 0


def test_consensus_summary_counts(client, db):
    _seed_consensus_row(db, ticker="CCCC3", discount=45.0, n_analysts=12, reliability="alta")
    _seed_consensus_row(db, ticker="DDDD3", discount=5.0, n_analysts=4, reliability="moderada")

    r = client.get("/consensus/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["n_assets"] == 2
    assert body["n_discount_above_40"] == 1
    assert body["n_discount_above_20"] == 1
    assert body["n_high_reliability"] == 1


def test_company_consensus_404_without_coverage(client, db):
    asset = Asset(ticker="NOCOV3", yahoo_symbol="NOCOV3.SA", name="Sem cobertura", type="STOCK")
    db.add(asset)
    db.commit()
    r = client.get("/companies/NOCOV3/consensus")
    assert r.status_code == 404


def test_company_consensus_unknown_ticker_404(client, db):
    assert client.get("/companies/XXXXX/consensus").status_code == 404
