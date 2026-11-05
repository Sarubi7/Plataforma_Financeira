"""Testes de integração do serviço de Consenso (Yahoo mockado, sem rede). Ver
tests/test_yahoo_provider.py para o padrão de mock e tests/test_consensus_engine.py
para as fórmulas puras."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from app.config import settings
from app.models import AnalystConsensus, Asset, AssetPriceLatest
from app.models.base import utcnow
from app.providers.registry import reset_registry
from app.services.consensus import compute_and_persist, compute_consensus, load_consensus


class _FakeConsensusTicker:
    def __init__(self, info: dict, recommendations: pd.DataFrame | None = None):
        self.info = info
        self.recommendations = recommendations


@pytest.fixture
def enable_yahoo(monkeypatch):
    monkeypatch.setattr(settings, "provider_yahoo_enabled", True)
    reset_registry()

    def _install(info: dict, recommendations: pd.DataFrame | None = None):
        import yfinance as yf

        monkeypatch.setattr(
            yf, "Ticker", lambda _symbol: _FakeConsensusTicker(info, recommendations)
        )

    yield _install
    reset_registry()


def _make_asset(db, ticker: str = "TEST3") -> Asset:
    asset = Asset(ticker=ticker, yahoo_symbol=f"{ticker}.SA", name=f"{ticker} SA", type="STOCK")
    db.add(asset)
    db.flush()
    db.add(
        AssetPriceLatest(asset_id=asset.id, ref_date=date.today(), price=50.71, fetched_at=utcnow())
    )
    db.commit()
    return asset


_RECS = pd.DataFrame(
    {
        "period": ["0m"],
        "strongBuy": [4],
        "buy": [8],
        "hold": [1],
        "sell": [0],
        "strongSell": [0],
    }
)


def test_compute_consensus_full(db, enable_yahoo):
    asset = _make_asset(db)
    enable_yahoo(
        {
            "targetMeanPrice": 60.96,
            "targetMedianPrice": 60.25,
            "targetHighPrice": 72.0,
            "targetLowPrice": 55.0,
            "numberOfAnalystOpinions": 12,
            "recommendationMean": 1.46,
            "currentPrice": 50.71,
        },
        _RECS,
    )
    r = compute_consensus(db, asset)
    assert r is not None
    assert r.discount_vs_mean_pct == pytest.approx(20.21, abs=0.01)
    assert r.reliability == "alta"
    assert r.current_distribution is not None


def test_compute_consensus_without_price_returns_none(db, enable_yahoo):
    asset = Asset(ticker="NOPRICE3", yahoo_symbol="NOPRICE3.SA", name="Sem preço", type="STOCK")
    db.add(asset)
    db.commit()
    enable_yahoo({"targetMeanPrice": 10.0, "numberOfAnalystOpinions": 5})
    assert compute_consensus(db, asset) is None


def test_compute_consensus_without_analyst_coverage_returns_none(db, enable_yahoo):
    asset = _make_asset(db, "NOCOV3")
    enable_yahoo({"currentPrice": 50.71})  # sem targetMeanPrice nem numberOfAnalystOpinions
    assert compute_consensus(db, asset) is None


def test_compute_consensus_skips_non_stock_types(db):
    asset = Asset(ticker="FUND11", name="Fundo", type="FII")
    db.add(asset)
    db.commit()
    assert compute_consensus(db, asset) is None


def test_compute_and_persist_writes_snapshot(db, enable_yahoo):
    asset = _make_asset(db, "PERS3")
    enable_yahoo(
        {
            "targetMeanPrice": 60.96,
            "targetMedianPrice": 60.25,
            "targetHighPrice": 72.0,
            "targetLowPrice": 55.0,
            "numberOfAnalystOpinions": 12,
            "recommendationMean": 1.46,
            "currentPrice": 50.71,
        },
        _RECS,
    )
    row = compute_and_persist(db, asset)
    db.commit()
    assert row is not None
    assert isinstance(row, AnalystConsensus)
    assert row.as_of == date.today()
    assert row.reliability_reasons_json in (None, [])

    loaded = load_consensus(db, [asset.id]).get(asset.id)
    assert loaded is not None
    assert loaded.id == row.id
    assert loaded.discount_band is not None
