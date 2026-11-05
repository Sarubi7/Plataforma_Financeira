"""Testes de integração da Matriz de Oportunidades (serviço + API)."""

from __future__ import annotations

from datetime import date

from app.models import (
    AnalystConsensus,
    Asset,
    AssetPriceLatest,
    Company,
    CompanyFundamentals,
    CompanyValuation,
    Portfolio,
    PortfolioPosition,
)
from app.models.base import utcnow
from app.services.opportunities import build_opportunity_matrix


def _seed(db):
    company = Company(corporate_name="Teste SA", trade_name="TEST", sector="Tecnologia")
    db.add(company)
    db.flush()
    asset = Asset(ticker="TEST3", name="Teste SA", type="STOCK", company_id=company.id)
    db.add(asset)
    db.flush()
    db.add(
        AssetPriceLatest(asset_id=asset.id, ref_date=date.today(), price=10.0, fetched_at=utcnow())
    )
    db.add(
        CompanyFundamentals(
            asset_id=asset.id,
            source_key="internal_calc",
            fetched_at=utcnow(),
            fundamental_score=75.0,
        )
    )
    db.add(
        CompanyValuation(
            asset_id=asset.id,
            as_of=date.today(),
            computed_at=utcnow(),
            confidence="high",
            price_at_calc=10.0,
            consolidated_fair_value=15.0,
            margin_of_safety_pct=33.3,
            margin_of_safety_band="Desconto muito atrativo",
        )
    )
    db.add(
        AnalystConsensus(
            asset_id=asset.id,
            as_of=date.today(),
            computed_at=utcnow(),
            price_at_calc=10.0,
            target_mean=12.0,
            target_median=11.0,
            discount_vs_mean_pct=20.0,
            discount_vs_median_pct=10.0,
            discount_band="Desconto moderado",
            recommendation_label="Compra",
            n_analysts=8,
            reliability="moderada",
        )
    )

    portfolio = Portfolio(name="Minha Carteira", is_default=True)
    db.add(portfolio)
    db.flush()
    db.add(
        PortfolioPosition(
            portfolio_id=portfolio.id, asset_id=asset.id, quantity=100.0, avg_price=9.0
        )
    )

    benchmark = Portfolio(name="Carteira Quantitativa Ótima", is_model_benchmark=True)
    db.add(benchmark)
    db.flush()
    db.add(
        PortfolioPosition(
            portfolio_id=benchmark.id, asset_id=asset.id, quantity=50.0, avg_price=9.5
        )
    )

    db.commit()
    return asset


def test_build_opportunity_matrix(db):
    _seed(db)
    rows = build_opportunity_matrix(db)
    assert len(rows) == 1
    r = rows[0]
    assert r.ticker == "TEST3"
    assert r.margin_of_safety_pct == 33.3
    assert r.discount_vs_median_pct == 10.0
    assert r.fundamental_score == 75.0
    assert r.classification == "Oportunidade"
    assert r.n_portfolios == 2
    assert r.held_by_own is True
    assert r.held_by_model is True
    kinds = {h.kind for h in r.holdings}
    assert kinds == {"minha_carteira", "modelo"}


def test_opportunity_matrix_api(client, db):
    _seed(db)
    r = client.get("/opportunities/matrix")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["ticker"] == "TEST3"
    assert item["classification"] == "Oportunidade"
    assert item["n_portfolios"] == 2
    assert len(item["holdings"]) == 2


def test_opportunity_matrix_api_all_sort_options(client, db):
    """Regressão: todo valor aceito pelo parâmetro `sort` precisa funcionar sem
    500 (cada chave em _SORT_GETTERS deve existir de fato)."""
    _seed(db)
    for sort in [
        "discount",
        "margin_of_safety_pct",
        "discount_vs_median_pct",
        "fundamental_score",
        "n_portfolios",
        "n_analysts",
        "price",
    ]:
        for order in ["asc", "desc"]:
            r = client.get(f"/opportunities/matrix?sort={sort}&order={order}")
            assert r.status_code == 200, (sort, order, r.text)


def test_opportunity_matrix_api_filters(client, db):
    _seed(db)
    assert client.get("/opportunities/matrix?classification=Monitorar").json()["total"] == 0
    assert client.get("/opportunities/matrix?classification=Oportunidade").json()["total"] == 1
    assert client.get("/opportunities/matrix?min_portfolios=3").json()["total"] == 0
    assert client.get("/opportunities/matrix?only_own=true").json()["total"] == 1
    assert client.get("/opportunities/matrix?sector=Tecnologia").json()["total"] == 1
    assert client.get("/opportunities/matrix?sector=Financeiro").json()["total"] == 0
    assert client.get("/opportunities/matrix?search=TEST3").json()["total"] == 1
    assert client.get("/opportunities/matrix?search=teste").json()["total"] == 1
    assert client.get("/opportunities/matrix?search=zzzz").json()["total"] == 0
