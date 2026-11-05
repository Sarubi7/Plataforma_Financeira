"""Testes do YahooFinanceProvider com yfinance mockado (sem rede)."""

from datetime import date

import pandas as pd
import pytest

from app.providers.base import DataNotFound
from app.providers.yahoo import YahooFinanceProvider


class _FakeFastInfo(dict):
    pass


class _FakeTicker:
    def __init__(
        self,
        df: pd.DataFrame | None,
        fast: dict | None = None,
        info: dict | None = None,
        recommendations: pd.DataFrame | None = None,
    ):
        self._df = df
        self._fast = _FakeFastInfo(fast or {})
        self.info = info or {}
        self.recommendations = recommendations

    def history(self, **_kwargs):
        if self._df is None:
            return pd.DataFrame()
        return self._df

    @property
    def fast_info(self):
        return self._fast


def _hist_df() -> pd.DataFrame:
    idx = pd.to_datetime(["2026-09-03", "2026-09-04", "2026-09-05"])
    return pd.DataFrame(
        {
            "Open": [100.0, 101.0, 102.0],
            "High": [103.0, 104.0, 105.0],
            "Low": [99.0, 100.0, 101.0],
            "Close": [102.0, 103.0, 104.0],
            "Adj Close": [101.5, 102.5, 103.5],
            "Volume": [1000, 1100, 1200],
        },
        index=idx,
    )


@pytest.fixture
def patch_yf(monkeypatch):
    def _install(ticker: _FakeTicker):
        import yfinance as yf

        monkeypatch.setattr(yf, "Ticker", lambda _symbol: ticker)

    return _install


def test_get_history_maps_bars(patch_yf):
    patch_yf(_FakeTicker(_hist_df()))
    hist = YahooFinanceProvider().get_history("^BVSP")

    assert hist.adjusted is True
    assert len(hist.bars) == 3
    assert hist.bars[0].bar_date == date(2026, 9, 3)
    assert hist.bars[-1].close == 104.0
    assert hist.bars[-1].adj_close == 103.5


def test_get_history_empty_raises(patch_yf):
    patch_yf(_FakeTicker(None))
    with pytest.raises(DataNotFound):
        YahooFinanceProvider().get_history("FOO.SA")


def test_get_quote_computes_change(patch_yf):
    fast = {
        "last_price": 103.0,
        "previous_close": 100.0,
        "currency": "BRL",
        "year_high": 120.0,
        "year_low": 80.0,
        "last_volume": 5000,
    }
    patch_yf(_FakeTicker(_hist_df(), fast))
    q = YahooFinanceProvider().get_quote("PETR4.SA")

    assert q.price == 103.0
    assert q.change_abs == pytest.approx(3.0)
    assert q.change_pct == pytest.approx(3.0)
    assert q.week52_high == 120.0
    assert q.ref_date == date(2026, 9, 5)
    assert q.source_key == "yahoo_finance"


def test_get_quote_without_price_raises(patch_yf):
    patch_yf(_FakeTicker(_hist_df(), {"currency": "BRL"}))
    with pytest.raises(DataNotFound):
        YahooFinanceProvider().get_quote("PETR4.SA")


def test_get_asset_info(patch_yf):
    patch_yf(_FakeTicker(_hist_df(), {"market_cap": 5.0e11, "shares": 1.3e10, "currency": "BRL"}))
    info = YahooFinanceProvider().get_asset_info("VALE3.SA")
    assert info.market_cap == 5.0e11
    assert info.shares_outstanding == 1.3e10


def test_get_valuation_fields(patch_yf):
    patch_yf(
        _FakeTicker(
            _hist_df(),
            info={
                "currentPrice": 50.0,
                "beta": 0.8,
                "freeCashflow": 1_000_000.0,
                "totalDebt": 500_000.0,
                "sharesOutstanding": 100_000.0,
                "sector": "Energy",
            },
        )
    )
    fields = YahooFinanceProvider().get_valuation_fields("PETR4.SA")
    assert fields["beta"] == 0.8
    assert fields["freeCashflow"] == 1_000_000.0
    assert fields["sector"] == "Energy"


def test_get_valuation_fields_without_price_raises(patch_yf):
    patch_yf(_FakeTicker(_hist_df(), info={"beta": 0.8}))
    with pytest.raises(DataNotFound):
        YahooFinanceProvider().get_valuation_fields("FOO.SA")


def test_get_recommendations_trend(patch_yf):
    recs = pd.DataFrame(
        {
            "period": ["0m", "-1m"],
            "strongBuy": [4, 3],
            "buy": [8, 8],
            "hold": [1, 2],
            "sell": [0, 0],
            "strongSell": [0, 0],
        }
    )
    patch_yf(_FakeTicker(_hist_df(), recommendations=recs))
    rows = YahooFinanceProvider().get_recommendations_trend("PETR4.SA")
    assert rows[0] == {
        "period": "0m",
        "strong_buy": 4,
        "buy": 8,
        "hold": 1,
        "sell": 0,
        "strong_sell": 0,
    }
    assert len(rows) == 2


def test_get_recommendations_trend_empty(patch_yf):
    patch_yf(_FakeTicker(_hist_df(), recommendations=pd.DataFrame()))
    assert YahooFinanceProvider().get_recommendations_trend("FOO.SA") == []
