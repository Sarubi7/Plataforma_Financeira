from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.config import settings
from app.ingestion.prices import purge_phantom_bars, refresh_prices
from app.models import Asset, AssetPriceHistory, AssetPriceLatest
from app.models.logs import DataQualityIssue
from app.providers.base import OHLCVBar, PriceHistory
from app.providers.registry import reset_registry
from app.services.assets import seed_assets
from app.services.data_sources import source_id_by_key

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


def _phantom_bar(d: date, close: float) -> OHLCVBar:
    """Padrão real observado do Yahoo: fechamento preenchido, resto zerado —
    nunca corresponde a um pregão de verdade."""
    return OHLCVBar(d, 0.0, 0.0, 0.0, close, close, 0.0)


def test_phantom_bar_is_rejected_not_written_to_history(db, yahoo):
    seed_assets(db)
    from app.providers.yahoo import YahooFinanceProvider

    def fake_batch(_self, symbols, start=None, end=None, _period=None):
        bars = [
            OHLCVBar(date(2026, 9, 1), 10.0, 10.1, 9.9, 10.0, 10.0, 1000),
            _phantom_bar(date(2026, 9, 2), 9.63),
        ]
        return {
            symbols[0]: PriceHistory(
                symbol=symbols[0], bars=bars, source_key="yahoo_finance", fetched_at=FETCHED
            )
        }

    yahoo.setattr(YahooFinanceProvider, "get_history_batch", fake_batch)

    result = refresh_prices(db, tickers=["PETR4"], triggered_by="USER")
    assert result.bars_written == 1  # só a barra boa
    assert result.bars_rejected == 1

    petr4 = db.scalar(select(Asset).where(Asset.ticker == "PETR4"))
    hist = db.scalars(
        select(AssetPriceHistory).where(AssetPriceHistory.asset_id == petr4.id)
    ).all()
    assert len(hist) == 1
    assert hist[0].date == date(2026, 9, 1)

    issue = db.scalar(select(DataQualityIssue).where(DataQualityIssue.issue_type == "INVALID_VALUE"))
    assert issue is not None
    assert "PETR4@2026-09-02" in issue.entity_ref


def test_phantom_bar_does_not_corrupt_latest_price(db, yahoo):
    seed_assets(db)
    from app.providers.yahoo import YahooFinanceProvider

    def fake_batch(_self, symbols, start=None, end=None, _period=None):
        bars = [
            OHLCVBar(date(2026, 9, 1), 10.0, 10.1, 9.9, 10.0, 10.0, 1000),
            _phantom_bar(date(2026, 9, 2), 9.63),  # "queda" fantasma -3,7%
        ]
        return {
            symbols[0]: PriceHistory(
                symbol=symbols[0], bars=bars, source_key="yahoo_finance", fetched_at=FETCHED
            )
        }

    yahoo.setattr(YahooFinanceProvider, "get_history_batch", fake_batch)
    refresh_prices(db, tickers=["PETR4"], triggered_by="USER")

    petr4 = db.scalar(select(Asset).where(Asset.ticker == "PETR4"))
    latest = db.get(AssetPriceLatest, petr4.id)
    assert latest.ref_date == date(2026, 9, 1)
    assert latest.price == 10.0


def test_purge_phantom_bars_cleans_up_old_rows_and_relatests(db):
    """Simula resíduo de antes da correção: grava a barra fantasma direto no
    banco (sem passar por refresh_prices, já corrigido) e confirma que a
    limpeza remove e recalcula asset_price_latest a partir da última barra boa."""
    seed_assets(db)
    petr4 = db.scalar(select(Asset).where(Asset.ticker == "PETR4"))
    sid = source_id_by_key(db, "yahoo_finance")

    db.add(
        AssetPriceHistory(
            asset_id=petr4.id, date=date(2026, 9, 1), open=10.0, high=10.1, low=9.9,
            close=10.0, adj_close=10.0, volume=1000, source_id=sid, fetched_at=FETCHED,
        )
    )
    db.add(
        AssetPriceHistory(
            asset_id=petr4.id, date=date(2026, 9, 2), open=0, high=0, low=0,
            close=9.63, adj_close=9.63, volume=0, source_id=sid, fetched_at=FETCHED,
        )
    )
    db.add(
        AssetPriceLatest(
            asset_id=petr4.id, ref_date=date(2026, 9, 2), price=9.63, change_pct=-3.7,
            source_id=sid, source_key="yahoo_finance", fetched_at=FETCHED, stale=False,
        )
    )
    db.commit()

    result = purge_phantom_bars(db)
    assert result.deleted == 1
    assert result.relatested == 1

    hist = db.scalars(
        select(AssetPriceHistory).where(AssetPriceHistory.asset_id == petr4.id)
    ).all()
    assert len(hist) == 1
    assert hist[0].date == date(2026, 9, 1)

    latest = db.get(AssetPriceLatest, petr4.id)
    assert latest.ref_date == date(2026, 9, 1)
    assert latest.price == 10.0


def test_purge_phantom_bars_is_noop_when_nothing_to_clean(db):
    seed_assets(db)
    assert purge_phantom_bars(db) == purge_phantom_bars(db)
    assert purge_phantom_bars(db).deleted == 0
