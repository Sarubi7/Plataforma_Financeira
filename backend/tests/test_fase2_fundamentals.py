from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.engines.scoring import compute_fundamental_scores
from app.models import Asset, CompanyFundamentals
from app.services.assets import seed_assets
from app.services.data_sources import source_id_by_key

FETCHED = datetime(2026, 9, 8, tzinfo=UTC)

# ticker -> (roe, roic, net_margin, revenue_cagr_5y, net_debt_ebitda, current_ratio, pl, pvp, dy)
_SAMPLE = {
    "WEGE3": (0.33, 0.24, 0.17, 0.11, -0.4, 1.6, 34.7, 11.5, 0.039),
    "PETR4": (0.28, 0.20, 0.24, 0.03, 0.97, 0.9, 4.6, 1.3, 0.077),
    "MGLU3": (-0.05, 0.02, -0.02, 0.30, 4.2, 1.1, None, 1.0, 0.0),
    "DIRR3": (0.37, 0.10, 0.20, 0.25, 0.45, 2.1, 7.0, 1.9, 0.13),
}


@pytest.fixture
def seeded(db):
    seed_assets(db)
    sid = source_id_by_key(db, "fundamentus")
    for ticker, vals in _SAMPLE.items():
        roe, roic, nm, cagr, nde, cr, pl, pvp, dy = vals
        a = db.scalar(select(Asset).where(Asset.ticker == ticker))
        db.add(
            CompanyFundamentals(
                asset_id=a.id, source_key="fundamentus", source_id=sid,
                ref_date=date(2026, 6, 30), fetched_at=FETCHED, confidence="medium",
                roe=roe, roic=roic, net_margin=nm, revenue_cagr_5y=cagr,
                net_debt_ebitda=nde, current_ratio=cr, pl=pl, pvp=pvp, dividend_yield=dy,
                market_cap=1e11, revenue_ttm=5e10, net_income_ttm=nm * 5e10,
            )
        )
    db.commit()
    compute_fundamental_scores(db)
    db.commit()
    return db


def test_scores_computed_and_ordered(seeded):
    rows = {
        r.asset_id: r for r in seeded.scalars(select(CompanyFundamentals))
    }
    scores = {seeded.get(Asset, aid).ticker: r.fundamental_score for aid, r in rows.items()}
    assert all(s is not None for s in scores.values())
    # WEGE3/DIRR3 (alta rentabilidade, baixa dívida) > MGLU3 (prejuízo, dívida alta)
    assert scores["WEGE3"] > scores["MGLU3"]
    assert scores["DIRR3"] > scores["MGLU3"]
    # componentes explicáveis
    wege = rows[seeded.scalar(select(Asset.id).where(Asset.ticker == "WEGE3"))]
    comps = wege.score_components["components"]
    assert {c["pillar"] for c in comps} == {
        "Rentabilidade", "Crescimento", "Endividamento", "Consistência"
    }
    assert wege.score_components["methodology_version"]


def test_assets_list_has_fundamental_columns(client, seeded):
    body = client.get("/assets?sort=fundamental_score&order=desc").json()
    wege = next(i for i in body["items"] if i["ticker"] == "WEGE3")
    assert wege["roe"] == 0.33
    assert wege["fundamental_score"] is not None
    assert wege["fundamentals_source"] == "fundamentus"


def test_screener_filters_and_reports_counts(client, seeded):
    r = client.get("/screener?criteria=roe:gte:0.25,net_debt_ebitda:lte:1.5").json()
    tickers = {i["ticker"] for i in r["items"]}
    assert "WEGE3" in tickers and "PETR4" in tickers and "DIRR3" in tickers
    assert "MGLU3" not in tickers
    assert r["matched"] == len(r["items"])
    assert r["with_data"] >= 3


def test_screener_rejects_bad_criteria(client, seeded):
    assert client.get("/screener?criteria=roe:between:0.1").status_code == 400
    assert client.get("/screener?criteria=xyz:gt:1").status_code == 400


def test_company_overview_and_score_endpoints(client, seeded):
    ov = client.get("/companies/WEGE3/overview").json()
    labels = {b["label"]: b["rating"] for b in ov["snapshot"]}
    assert labels["Saúde financeira"] == "Forte"
    assert labels["Endividamento"] == "Baixo"
    assert ov["fundamentals_source"]["key"] == "fundamentus"

    sc = client.get("/companies/WEGE3/score").json()
    assert sc["score"] is not None
    assert len(sc["components"]) == 4
    assert sc["methodology_version"]


def test_compare_marks_better_side(client, seeded):
    cmp = client.get("/compare?a=WEGE3&b=MGLU3").json()
    by = {r["key"]: r for r in cmp["rows"]}
    assert by["roe"]["better"] == "a"
    assert by["fundamental_score"]["better"] == "a"


def test_fundamentals_404_when_absent(client, seeded):
    # ABEV3 foi semeada mas não tem CompanyFundamentals
    assert client.get("/companies/ABEV3/fundamentals").status_code == 404
    assert client.get("/companies/ZZZZ9/overview").status_code == 404
