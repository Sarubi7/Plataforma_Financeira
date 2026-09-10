"""Construção dinâmica do universo da B3 (Fundamentus + CSVs curados)."""

import pytest
from sqlalchemy import select

from app.models import Asset
from app.services.universe import build_universe


@pytest.fixture
def fake_fundamentus(monkeypatch):
    resultado = {
        "PETR4": {"liquidity_2m": 1.8e9, "roe": 0.27, "net_margin": 0.24},
        "PETR3": {"liquidity_2m": 3.0e8, "roe": 0.27, "net_margin": 0.24},
        "JHSF3": {"liquidity_2m": 3.7e7, "roe": 0.28, "net_margin": 0.51},
        "CURY3": {"liquidity_2m": 1.1e8, "roe": 0.66, "net_margin": 0.20},
        "TAEE11": {"liquidity_2m": 8.3e7, "roe": 0.20, "net_margin": 0.36},
        "XPTO3": {"liquidity_2m": 0.0, "roe": None, "net_margin": None},  # sem liquidez
    }
    fiis = [
        ("MXRF11", "Multicategoria", 5.0e6),
        ("KNRI11", "Híbrido", 3.0e6),
        ("ZZZZ11", "Outros", 0.0),  # sem liquidez
    ]
    monkeypatch.setattr(
        "app.providers.fundamentus.FundamentusProvider._fetch_resultado",
        lambda self, force=False: resultado,
    )
    monkeypatch.setattr(
        "app.providers.fundamentus.FundamentusProvider.list_fiis",
        lambda self: fiis,
    )


def test_build_universe_filters_and_types(db, fake_fundamentus):
    r = build_universe(db)

    tickers = {a.ticker: a for a in db.scalars(select(Asset).where(Asset.is_active.is_(True)))}
    assert "JHSF3" in tickers and "CURY3" in tickers
    assert "XPTO3" not in tickers  # liquidez 0 -> fora
    assert "ZZZZ11" not in tickers

    assert tickers["TAEE11"].type == "UNIT"
    assert tickers["PETR4"].type == "STOCK"
    assert tickers["MXRF11"].type == "FII"

    # ETFs e BDRs vêm dos CSVs curados
    assert tickers["BOVA11"].type == "ETF"
    assert tickers["AAPL34"].type == "BDR"
    assert tickers["KNRI11"].type == "FII"
    assert r.by_type.get("FII", 0) >= 2
    assert r.total == db.query(Asset).filter(Asset.is_active.is_(True)).count()


def test_build_universe_groups_share_classes(db, fake_fundamentus):
    build_universe(db)
    p3 = db.scalar(select(Asset).where(Asset.ticker == "PETR3"))
    p4 = db.scalar(select(Asset).where(Asset.ticker == "PETR4"))
    assert p3.company_id is not None
    assert p3.company_id == p4.company_id  # mesma empresa


def test_build_universe_idempotent_and_deactivates(db, fake_fundamentus, monkeypatch):
    build_universe(db)
    n1 = db.query(Asset).filter(Asset.is_active.is_(True)).count()

    # segunda rodada: JHSF3 some das fontes
    monkeypatch.setattr(
        "app.providers.fundamentus.FundamentusProvider._fetch_resultado",
        lambda self, force=False: {
            "PETR4": {"liquidity_2m": 1.8e9},
            "PETR3": {"liquidity_2m": 3.0e8},
            "CURY3": {"liquidity_2m": 1.1e8},
            "TAEE11": {"liquidity_2m": 8.3e7},
        },
    )
    r2 = build_universe(db)
    jhsf = db.scalar(select(Asset).where(Asset.ticker == "JHSF3"))
    assert jhsf.is_active is False
    assert jhsf.status == "DELISTED"
    assert r2.created == 0
    assert db.query(Asset).filter(Asset.is_active.is_(True)).count() == n1 - 1
