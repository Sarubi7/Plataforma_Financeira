from datetime import UTC, date, datetime


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["methodology_version"]


def test_root_has_disclaimer(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "recomenda" in r.json()["disclaimer"].lower()


def test_indicators_empty_then_populated(client, monkeypatch):
    assert client.get("/market/indicators").json() == []

    from app.providers.base import MacroPoint, MacroSeries

    def fake(self, code, start=None, end=None):
        return MacroSeries(
            code=code, name="X", unit="% a.a.", category="rate",
            points=[MacroPoint(ref_date=date(2026, 9, 8), value=10.65)],
            source_key="bacen_sgs",
            fetched_at=datetime(2026, 9, 8, tzinfo=UTC),
        )

    monkeypatch.setattr("app.providers.bacen.BacenProvider.get_series", fake)

    r = client.post("/data/refresh")
    assert r.status_code == 200
    assert "SELIC_META" in r.json()["macro_ok"]

    indicators = client.get("/market/indicators").json()
    codes = {i["code"] for i in indicators}
    assert "SELIC_META" in codes
    selic = next(i for i in indicators if i["code"] == "SELIC_META")
    assert selic["data"]["value"] == 10.65
    assert selic["data"]["source"]["key"] == "bacen_sgs"
    assert selic["data"]["source"]["official"] is True
    assert selic["data"]["fetched_at"] is not None


def test_data_status_reports_last_run(client, monkeypatch):
    from app.providers.base import ProviderUnavailable

    def boom(self, code, start=None, end=None):
        raise ProviderUnavailable("indisponível")

    monkeypatch.setattr("app.providers.bacen.BacenProvider.get_series", boom)
    client.post("/data/refresh")

    status = client.get("/data/status").json()
    assert any(s["entity"] == "macro" and s["status"] == "FAILED" for s in status)
