from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.config import settings
from app.ingestion.prices import refresh_prices
from app.models import Asset, AssetPriceHistory, AssetPriceLatest
from app.models.logs import DataQualityIssue
from app.providers.base import OHLCVBar, PriceHistory
from app.providers.registry import reset_registry
from app.services.assets import seed_assets

FETCHED = datetime(2026, 9, 8, tzinfo=UTC)


def _hist(symbol, closes):
    bars = [
        OHLCVBar(date(2026, 9, 1 + i), c, c * 1.01, c * 0.99, c, c, 1000 + i)
        for i, c in enumerate(closes)
    ]
    return PriceHistory(symbol=symbol, bars=bars, source_key="yahoo_finance", fetched_at=FETCHED)


@pytest.fixture
def yahoo(monkeypatch):
    monkeypatch.setattr(settings, "provider_yahoo_enabled", True)
    reset_registry()
    yield monkeypatch
    reset_registry()


def test_refresh_prices_writes_history_and_latest(db, yahoo):
    seed_assets(db)
    from app.providers.yahoo import YahooFinanceProvider

    def fake_batch(_self, symbols, start=None, end=None, _period=None):
        return {s: _hist(s, [10.0, 10.5, 10.2]) for s in symbols[:2]}

    yahoo.setattr(YahooFinanceProvider, "get_history_batch", fake_batch)

    result = refresh_prices(db, tickers=["PETR4", "VALE3"], triggered_by="USER")
    assert result.bars_written == 6
    assert result.quotes_updated == 2

    petr4 = db.scalar(select(Asset).where(Asset.ticker == "PETR4"))
    hist = db.scalars(
        select(AssetPriceHistory).where(AssetPriceHistory.asset_id == petr4.id)
    ).all()
    assert len(hist) == 3

    latest = db.get(AssetPriceLatest, petr4.id)
    assert latest.price == 10.2
    assert latest.change_pct == pytest.approx((10.2 / 10.5 - 1) * 100)
    assert latest.week52_high == 10.5
    assert latest.week52_low == 10.0


def test_incremental_run_adds_no_duplicates(db, yahoo):
    seed_assets(db)
    from app.providers.yahoo import YahooFinanceProvider

    yahoo.setattr(
        YahooFinanceProvider,
        "get_history_batch",
        lambda _s, symbols, start=None, end=None, _period=None: {
            symbols[0]: _hist(symbols[0], [10.0, 10.5])
        },
    )
    refresh_prices(db, tickers=["PETR4"])
    second = refresh_prices(db, tickers=["PETR4"])
    assert second.bars_written == 0


def test_price_outlier_flagged(db, yahoo):
    seed_assets(db)
    from app.providers.yahoo import YahooFinanceProvider

    yahoo.setattr(
        YahooFinanceProvider,
        "get_history_batch",
        lambda _s, symbols, start=None, end=None, _period=None: {
            symbols[0]: _hist(symbols[0], [10.0, 25.0])  # +150% num dia
        },
    )
    result = refresh_prices(db, tickers=["PETR4"])
    assert result.quality_flags == 1
    issue = db.scalar(select(DataQualityIssue).where(DataQualityIssue.issue_type == "OUTLIER"))
    assert issue is not None
    assert "PETR4" in issue.entity_ref


def test_no_market_provider_is_noop(db):
    seed_assets(db)
    result = refresh_prices(db, tickers=["PETR4"])  # Yahoo desligado no ambiente de teste
    assert result.bars_written == 0
    assert result.status == "SUCCESS"
