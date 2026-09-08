from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.config import settings
from app.ingestion.market_indices import refresh_market_indices
from app.models import MarketIndicator, MarketIndicatorHistory
from app.models.logs import DataUpdateLog
from app.providers.base import DataNotFound, OHLCVBar, PriceHistory
from app.providers.registry import reset_registry

_DOWN = {"^GSPC", "^IXIC", "^DJI", "^VIX", "GC=F", "CL=F", "BZ=F"}


def _fake_history(_self, symbol, start=None, end=None, _period=None):
    if symbol in _DOWN:
        raise DataNotFound(f"best-effort indisponível: {symbol}")
    return PriceHistory(
        symbol=symbol,
        bars=[
            OHLCVBar(date(2026, 9, 4), 100.0, 101.0, 99.0, 100.5, 100.5, 1000),
            OHLCVBar(date(2026, 9, 5), 100.5, 102.0, 100.0, 101.2, 101.2, 1200),
        ],
        source_key="yahoo_finance",
        fetched_at=datetime(2026, 9, 5, tzinfo=UTC),
    )


@pytest.fixture
def yahoo_enabled(monkeypatch):
    monkeypatch.setattr(settings, "provider_yahoo_enabled", True)
    reset_registry()
    from app.providers.yahoo import YahooFinanceProvider

    monkeypatch.setattr(YahooFinanceProvider, "get_history", _fake_history)
    yield
    reset_registry()


def test_ibov_ingested_best_effort_skipped(db, yahoo_enabled):
    result = refresh_market_indices(db, triggered_by="USER")

    assert "IBOV" in result.ok
    assert _DOWN and {"SP500", "NASDAQ", "DOW", "VIX", "GOLD", "WTI", "BRENT"} <= set(result.skipped)
    assert not result.failed
    assert result.status == "PARTIAL"

    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == "IBOV"))
    assert ind is not None
    assert ind.latest_value == 101.2
    assert ind.latest_ref_date == date(2026, 9, 5)
    assert ind.category == "index"

    hist = db.scalars(
        select(MarketIndicatorHistory).where(MarketIndicatorHistory.indicator_id == ind.id)
    ).all()
    assert len(hist) == 2

    # best-effort indisponível é registrado como PARTIAL, não FAILED
    log = db.scalar(
        select(DataUpdateLog)
        .where(DataUpdateLog.scope == "GOLD")
        .order_by(DataUpdateLog.id.desc())
    )
    assert log.status == "PARTIAL"
    assert "best-effort" in log.error_text


def test_incremental_second_run_no_new_rows(db, yahoo_enabled):
    refresh_market_indices(db, codes=["IBOV"])
    second = refresh_market_indices(db, codes=["IBOV"])
    assert second.rows == 0
