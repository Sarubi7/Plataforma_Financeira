"""Importação de carteiras recomendadas externas (agregadores públicos)."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy import select

from app.ingestion.external_portfolios import parse_article
from app.models import ExternalPortfolio, Portfolio
from app.services import external_portfolios as svc
from tests.test_model_portfolio import universe  # noqa: F401  (fixture)

URL = "https://www.suno.com.br/noticias/exemplo-mt/"

_HTML = """
<html><head><title>Carteiras de ações para teste</title></head>
<body><article>
<p>A BTG Pactual recomenda PETR4, VALE3 e ITUB4 para o mês, mantendo o foco em
qualidade e dividendos.</p>
<p>Já a XP Investimentos prefere WEGE3, BBAS3, EGIE3 e TAEE11, apostando em
setores defensivos.</p>
<p>Apenas uma citação de PSSA3 sem nenhuma casa por perto.</p>
<p>A FLRY3 aparece em pouca liquidez, não citada por nenhuma casa conhecida.</p>
</article></body></html>
"""


@pytest.fixture
def mock_fetch(monkeypatch):
    monkeypatch.setattr("app.ingestion.external_portfolios.get_text", lambda url: _HTML)


def test_parse_article_attributes_tickers_per_house(mock_fetch, universe):  # noqa: F811
    known = {
        "PETR4",
        "VALE3",
        "ITUB4",
        "WEGE3",
        "BBAS3",
        "EGIE3",
        "TAEE11",
        "PSSA3",
        "FLRY3",
    }
    r = parse_article(URL, known)
    assert r.source_name == "Suno Notícias"
    by_house = {h.house: h.tickers for h in r.houses}
    assert by_house["BTG Pactual"] == ["ITUB4", "PETR4", "VALE3"]
    assert by_house["XP Investimentos"] == ["BBAS3", "EGIE3", "TAEE11", "WEGE3"]
    # PSSA3/FLRY3 não têm casa única no parágrafo -> não entram em lugar nenhum
    assert "PSSA3" not in [t for ts in by_house.values() for t in ts]


def test_preview_import_service(mock_fetch, universe):  # noqa: F811
    parsed = svc.preview_import(universe, URL)
    houses = {h.house for h in parsed.houses}
    assert {"BTG Pactual", "XP Investimentos"} <= houses


def test_save_import_creates_real_portfolio_equal_weighted(universe):  # noqa: F811
    db = universe
    created = svc.save_import(
        db,
        url=URL,
        source_name="Suno Notícias",
        reference_month=date(2025, 6, 1),
        houses=[svc.HouseSelection(house="BTG Pactual", tickers=["PETR4", "VALE3", "ITUB4"])],
    )
    assert len(created) == 1
    p = created[0]
    assert p.is_external_reference is True
    assert len(p.positions) == 3
    values = [pos.quantity * pos.avg_price for pos in p.positions]
    assert all(abs(v - svc.NOTIONAL / 3) < 1.0 for v in values)

    ext = db.scalar(select(ExternalPortfolio).where(ExternalPortfolio.portfolio_id == p.id))
    assert ext is not None
    assert ext.house == "BTG Pactual"
    assert ext.reference_month == date(2025, 6, 1)


def test_save_import_is_idempotent_by_house_and_month(universe):  # noqa: F811
    db = universe
    kwargs = {
        "url": URL,
        "source_name": "Suno Notícias",
        "reference_month": date(2025, 6, 1),
        "houses": [svc.HouseSelection(house="BTG Pactual", tickers=["PETR4", "VALE3", "ITUB4"])],
    }
    p1 = svc.save_import(db, **kwargs)[0]
    p2 = svc.save_import(db, **kwargs)[0]
    assert p1.id == p2.id
    n = db.scalar(select(ExternalPortfolio.id).where(ExternalPortfolio.house == "BTG Pactual"))
    assert n is not None
    count = len(
        list(db.scalars(select(ExternalPortfolio).where(ExternalPortfolio.house == "BTG Pactual")))
    )
    assert count == 1


def test_save_import_skips_house_below_min_tickers(universe):  # noqa: F811
    db = universe
    created = svc.save_import(
        db,
        url=URL,
        source_name="Suno Notícias",
        reference_month=date(2025, 6, 1),
        houses=[svc.HouseSelection(house="XP Investimentos", tickers=["PETR4", "VALE3"])],
    )
    assert created == []
    assert db.scalar(select(Portfolio.id).where(Portfolio.is_external_reference.is_(True))) is None


def test_api_preview_and_import(mock_fetch, client, universe):  # noqa: F811
    r = client.post("/external-portfolios/preview", json={"url": URL})
    assert r.status_code == 200
    body = r.json()
    houses = {h["house"]: h["tickers"] for h in body["houses"]}
    assert houses["BTG Pactual"] == ["ITUB4", "PETR4", "VALE3"]

    r2 = client.post(
        "/external-portfolios/import",
        json={
            "url": URL,
            "source_name": body["source_name"],
            "reference_month": "2025-06-01",
            "houses": [{"house": "BTG Pactual", "tickers": houses["BTG Pactual"]}],
        },
    )
    assert r2.status_code == 200
    assert r2.json()[0]["house"] == "BTG Pactual"

    r3 = client.get("/external-portfolios")
    assert r3.status_code == 200
    assert len(r3.json()) == 1
