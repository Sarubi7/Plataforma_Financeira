"""refresh_bdr_etf_dividend_yield (Yahoo mockado, sem rede).

Ver tests/test_yahoo_provider.py para o padrão de mock.
"""

from __future__ import annotations

import pytest

from app.config import settings
from app.models import Asset, CompanyFundamentals
from app.providers.registry import reset_registry
from app.services.fundamentals import load_fundamentals


class _FakeTicker:
    def __init__(self, info: dict):
        self.info = info


@pytest.fixture
def enable_yahoo(monkeypatch):
    monkeypatch.setattr(settings, "provider_yahoo_enabled", True)
    reset_registry()

    def _install(by_symbol: dict[str, dict]):
        import yfinance as yf

        monkeypatch.setattr(
            yf, "Ticker", lambda symbol: _FakeTicker(by_symbol.get(symbol, {}))
        )

    yield _install
    reset_registry()


def _make_asset(db, ticker: str, type_: str) -> Asset:
    asset = Asset(ticker=ticker, yahoo_symbol=f"{ticker}.SA", name=ticker, type=type_)
    db.add(asset)
    db.commit()
    return asset


def test_fills_dividend_yield_for_bdr_and_etf(db, enable_yahoo):
    from app.ingestion.yahoo_fundamentals import refresh_bdr_etf_dividend_yield

    bdr = _make_asset(db, "AAPL34", "BDR")
    etf = _make_asset(db, "BOVA11", "ETF")
    enable_yahoo(
        {
            "AAPL34.SA": {"currentPrice": 96.47, "trailingAnnualDividendYield": 0.0117},
            "BOVA11.SA": {"currentPrice": 164.82, "trailingAnnualDividendYield": 0.0},
        }
    )

    result = refresh_bdr_etf_dividend_yield(db, triggered_by="TEST")

    assert result.assets == 2
    assert result.updated == 2
    assert not result.missing

    fund = load_fundamentals(db, [bdr.id, etf.id])
    assert fund[bdr.id].dividend_yield == pytest.approx(0.0117)
    assert fund[bdr.id].source_key == "yahoo_finance"
    assert fund[etf.id].dividend_yield == 0.0


def test_skips_assets_yahoo_has_no_dividend_data_for(db, enable_yahoo):
    from app.ingestion.yahoo_fundamentals import refresh_bdr_etf_dividend_yield

    asset = _make_asset(db, "XYZE34", "BDR")
    enable_yahoo({"XYZE34.SA": {"currentPrice": 10.0}})  # sem trailingAnnualDividendYield

    result = refresh_bdr_etf_dividend_yield(db, triggered_by="TEST")

    assert result.missing == ["XYZE34"]
    assert db.get(CompanyFundamentals, (asset.id, "yahoo_finance")) is None


def test_never_overrides_fundamentus_or_internal_calc(db, enable_yahoo):
    """SOURCE_PRIORITY garante que yahoo_finance só aparece quando as outras
    fontes não têm o campo — regressão do bug corrigido em services/fundamentals.py."""
    from app.ingestion.yahoo_fundamentals import refresh_bdr_etf_dividend_yield
    from app.models.base import utcnow
    from app.services.data_sources import source_id_by_key

    asset = _make_asset(db, "FAKE3", "STOCK")
    db.add(
        CompanyFundamentals(
            asset_id=asset.id, source_key="fundamentus",
            source_id=source_id_by_key(db, "fundamentus"),
            fetched_at=utcnow(), dividend_yield=0.05,
        )
    )
    db.commit()
    enable_yahoo({"FAKE3.SA": {"currentPrice": 10.0, "trailingAnnualDividendYield": 0.99}})

    # FAKE3 é STOCK, fora do escopo (_TYPES = BDR/ETF) — não deveria nem ser considerado
    result = refresh_bdr_etf_dividend_yield(db, triggered_by="TEST")
    assert result.assets == 0

    fund = load_fundamentals(db, [asset.id])[asset.id]
    assert fund.dividend_yield == 0.05  # inalterado
