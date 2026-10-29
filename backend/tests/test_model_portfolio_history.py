"""Histórico (snapshots imutáveis) da Carteira Quantitativa Ótima."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.models import AssetPriceHistory, ModelPortfolioSnapshot
from app.services.model_portfolio_history import auto_snapshot
from tests.test_model_portfolio import universe  # noqa: F401  (fixture)

BODY = {"assets": 12, "lookback": 252}


def test_snapshot_is_saved_once_per_identical_state(client, universe):  # noqa: F811
    r1 = client.post("/model-portfolios/snapshots", json=BODY)
    assert r1.status_code == 201
    j1 = r1.json()
    assert j1["created"] is True
    assert j1["snapshot"]["n_holdings"] >= 10

    r2 = client.post("/model-portfolios/snapshots", json=BODY)
    assert r2.json()["created"] is False  # mesma data, parâmetros e pesos
    assert r2.json()["snapshot"]["id"] == j1["snapshot"]["id"]

    lst = client.get("/model-portfolios/snapshots").json()
    assert len(lst) == 1


def test_snapshot_detail_has_full_portfolio_and_is_append_only(client, universe):  # noqa: F811
    sid = client.post("/model-portfolios/snapshots", json=BODY).json()["snapshot"]["id"]
    d = client.get(f"/model-portfolios/snapshots/{sid}").json()
    assert d["portfolio"]["data_ok"] is True
    assert len(d["portfolio"]["holdings"]) == d["n_holdings"]
    assert client.get("/model-portfolios/snapshots/9999").status_code == 404
    # imutável: não há rota de alteração/remoção
    assert client.delete(f"/model-portfolios/snapshots/{sid}").status_code == 405
    assert client.put(f"/model-portfolios/snapshots/{sid}", json={}).status_code == 405


def test_performance_since_snapshot_is_buy_and_hold(client, universe):  # noqa: F811
    db = universe
    snap = client.post("/model-portfolios/snapshots", json=BODY).json()["snapshot"]
    assert snap["performance"]["days_elapsed"] == 0
    assert snap["performance"]["return_pct"] is None  # nada decorrido ainda

    # +10% em todos os ativos no dia seguinte ao snapshot
    as_of = datetime.fromisoformat(snap["as_of"]).date()
    last = {
        r.asset_id: r
        for r in db.scalars(
            select(AssetPriceHistory).where(AssetPriceHistory.date == as_of)
        )
    }
    for aid, bar in last.items():
        db.add(
            AssetPriceHistory(
                asset_id=aid, date=as_of + timedelta(days=1), open=bar.close,
                high=bar.close, low=bar.close, close=bar.close * 1.1,
                adj_close=bar.adj_close * 1.1, volume=1e6, source_id=bar.source_id,
                fetched_at=datetime(2026, 9, 9, tzinfo=UTC),
            )
        )
    db.commit()

    got = client.get("/model-portfolios/snapshots").json()[0]["performance"]
    assert got["days_elapsed"] == 1
    assert abs(got["return_pct"] - 10.0) < 0.1
    assert got["coverage_pct"] == 100.0
    assert len(got["by_asset"]) >= 10


def test_compare_orders_old_to_new_and_reports_turnover(client, universe):  # noqa: F811
    a = client.post("/model-portfolios/snapshots", json=BODY).json()["snapshot"]
    b = client.post(
        "/model-portfolios/snapshots", json={"assets": 10, "lookback": 252}
    ).json()["snapshot"]
    assert a["id"] != b["id"]

    # passa na ordem invertida: a API ordena do mais antigo para o mais novo
    c = client.get(f"/model-portfolios/snapshots/compare?a={b['id']}&b={a['id']}").json()
    assert c["a"]["id"] <= c["b"]["id"]
    assert 0 <= c["turnover_pct"] <= 100
    assert c["delta"]["n_holdings"] == c["b"]["n_holdings"] - c["a"]["n_holdings"]
    assert c["same_methodology"] is True
    # tudo que entrou não estava em A; tudo que saiu estava
    entered = {x["ticker"] for x in c["entered"]}
    exited = {x["ticker"] for x in c["exited"]}
    assert not (entered & exited)


def test_auto_snapshot_is_idempotent(universe):  # noqa: F811
    s1 = auto_snapshot(universe, target_count=12, lookback=252)
    s2 = auto_snapshot(universe, target_count=12, lookback=252)
    assert s1 is not None and s1.trigger == "AUTO"
    assert s2.id == s1.id
    n = universe.scalar(select(func.count()).select_from(ModelPortfolioSnapshot))
    assert n == 1


def test_auto_snapshot_without_data_does_nothing(db):
    assert auto_snapshot(db) is None
