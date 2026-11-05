"""POST /data/refresh/full — atualização completa (pipeline mockado, sem rede)."""

from __future__ import annotations

import app.ingestion.refresh as refresh_mod


def _fake_summary(**overrides) -> refresh_mod.FullRefreshSummary:
    base = dict(
        universe_total=10, market_status="SUCCESS",
        fundamentals_status="SUCCESS", fundamentals_updated=10,
        cvm_status="SUCCESS", cvm_computed=2, asset_info_status="SUCCESS",
        valuation_status="SUCCESS", valuation_computed=2,
        consensus_status="SUCCESS", consensus_computed=2,
        bdr_etf_dy_status="SUCCESS", bdr_etf_dy_updated=1,
    )
    base.update(overrides)
    return refresh_mod.FullRefreshSummary(**base)


def test_refresh_full_runs_synchronously_in_tests(client, monkeypatch):
    called: dict = {}

    def fake(db, *, triggered_by="USER"):
        called["triggered_by"] = triggered_by
        return _fake_summary()

    monkeypatch.setattr(refresh_mod, "run_full_refresh", fake)

    r = client.post("/data/refresh/full")
    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "STARTED"
    assert body["running"] is False
    assert called["triggered_by"] == "USER"


def test_refresh_full_status_reports_running(client, monkeypatch):
    monkeypatch.setattr(refresh_mod, "_full_refresh_running", True)

    r = client.get("/data/refresh/full/status")
    assert r.status_code == 200
    body = r.json()
    assert body["running"] is True
    assert body["status"] == "RUNNING"


def test_refresh_full_reports_already_running_without_calling_pipeline(client, monkeypatch):
    monkeypatch.setattr(refresh_mod, "_full_refresh_running", True)
    calls = {"n": 0}

    def fake(db, *, triggered_by="USER"):
        calls["n"] += 1
        return _fake_summary()

    monkeypatch.setattr(refresh_mod, "run_full_refresh", fake)

    r = client.post("/data/refresh/full")
    assert r.status_code == 202
    body = r.json()
    assert body["running"] is True
    assert body["status"] == "RUNNING"
    assert calls["n"] == 0


def test_full_refresh_summary_status_reflects_worst_job():
    assert _fake_summary().status == "SUCCESS"
    assert _fake_summary(cvm_status="PARTIAL").status == "PARTIAL"
    assert _fake_summary(cvm_status="FAILED").status == "PARTIAL"  # outros jobs tiveram sucesso
    all_failed = _fake_summary(
        market_status="FAILED", fundamentals_status="FAILED", cvm_status="FAILED",
        asset_info_status="FAILED", valuation_status="FAILED", consensus_status="FAILED",
        bdr_etf_dy_status="FAILED",
    )
    assert all_failed.status == "FAILED"
