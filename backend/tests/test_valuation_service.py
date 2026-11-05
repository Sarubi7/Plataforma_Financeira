"""Testes de integração do serviço de Valuation (fundamentos + Yahoo + Selic
combinados). Mocka yfinance — sem rede. Ver tests/test_yahoo_provider.py para o
padrão de mock e tests/test_valuation_engine.py para as fórmulas puras."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.config import settings
from app.models import (
    Asset,
    AssetPriceLatest,
    Company,
    CompanyFundamentals,
    CompanyValuation,
    MarketIndicator,
    MarketIndicatorHistory,
)
from app.models.base import utcnow
from app.providers.registry import reset_registry
from app.services.data_sources import source_id_by_key
from app.services.valuation import compute_and_persist, compute_fair_value, load_valuations


class _FakeInfoTicker:
    def __init__(self, info: dict):
        self.info = info


@pytest.fixture
def enable_yahoo(monkeypatch):
    """Liga o provider Yahoo e mocka yfinance.Ticker (sem rede)."""
    monkeypatch.setattr(settings, "provider_yahoo_enabled", True)
    reset_registry()

    def _install(info: dict):
        import yfinance as yf

        monkeypatch.setattr(yf, "Ticker", lambda _symbol: _FakeInfoTicker(info))

    yield _install
    reset_registry()


def _seed_selic(db, pct: float = 10.0):
    ind = MarketIndicator(code="SELIC_META", name="Selic Meta", unit="% a.a.", category="rate")
    db.add(ind)
    db.flush()
    db.add(
        MarketIndicatorHistory(
            indicator_id=ind.id,
            ref_date=date.today() - timedelta(days=1),
            value=pct,
            fetched_at=utcnow(),
        )
    )
    db.commit()


def _make_asset(db, *, ticker: str, is_financial: bool, sector: str) -> Asset:
    company = Company(
        corporate_name=f"{ticker} SA", trade_name=ticker, sector=sector, is_financial=is_financial
    )
    db.add(company)
    db.flush()
    asset = Asset(
        ticker=ticker,
        yahoo_symbol=f"{ticker}.SA",
        name=f"{ticker} SA",
        type="STOCK",
        company_id=company.id,
    )
    db.add(asset)
    db.flush()

    source_id = source_id_by_key(db, "internal_calc")
    db.add(
        CompanyFundamentals(
            asset_id=asset.id,
            source_key="internal_calc",
            source_id=source_id,
            ref_date=date.today(),
            fetched_at=utcnow(),
            confidence="high",
            lpa=5.0,
            vpa=20.0,
            market_cap=1_000_000.0,
            shares_outstanding=100_000.0,
            net_debt=100_000.0,
            revenue_ttm=500_000.0,
            ebitda_margin=0.30,
            pl=10.0,
            pvp=1.2,
            ev_ebitda=6.0,
            gross_debt=150_000.0,
        )
    )
    db.add(
        AssetPriceLatest(
            asset_id=asset.id,
            ref_date=date.today(),
            price=8.0,
            fetched_at=utcnow(),
        )
    )
    db.commit()
    return asset


def _seed_sector_peers(db, sector: str, n: int = 3) -> None:
    """Mais algumas empresas do mesmo setor p/ a mediana setorial ter amostra (>=3)."""
    for i in range(n):
        company = Company(corporate_name=f"Peer {i}", trade_name=f"PEER{i}", sector=sector)
        db.add(company)
        db.flush()
        asset = Asset(ticker=f"PEER{i}3", name=f"Peer {i}", type="STOCK", company_id=company.id)
        db.add(asset)
        db.flush()
        db.add(
            CompanyFundamentals(
                asset_id=asset.id,
                source_key="internal_calc",
                fetched_at=utcnow(),
                pl=12.0 + i,
                pvp=1.5 + i * 0.1,
                ev_ebitda=7.0 + i,
            )
        )
    db.commit()


def test_compute_fair_value_non_financial(db, enable_yahoo):
    _seed_selic(db)
    asset = _make_asset(db, ticker="TEST3", is_financial=False, sector="Tecnologia")
    _seed_sector_peers(db, "Tecnologia")
    enable_yahoo(
        {
            "currentPrice": 8.0,
            "beta": 1.0,
            "freeCashflow": 80_000.0,
            "operatingCashflow": 100_000.0,
            "totalDebt": 150_000.0,
            "totalCash": 50_000.0,
            "sharesOutstanding": 100_000.0,
            "marketCap": 1_000_000.0,
        }
    )

    r = compute_fair_value(db, asset)
    assert r is not None
    assert r.sector_class == "non_financial"
    # Graham = sqrt(22.5 * 5 * 20) ≈ 47.4
    assert r.graham_fair_value == pytest.approx(47.43, abs=0.1)
    assert r.owner_earnings == pytest.approx(80_000.0)
    assert r.wacc is not None and r.wacc > 0
    assert r.dcf_base is not None
    assert r.consolidated_fair_value is not None
    assert r.margin_of_safety_pct is not None
    assert "notes" in r.inputs


def test_compute_fair_value_financial_uses_only_pvp(db, enable_yahoo):
    _seed_selic(db)
    asset = _make_asset(db, ticker="BANK3", is_financial=True, sector="Bancos")
    _seed_sector_peers(db, "Bancos")
    enable_yahoo({"currentPrice": 8.0, "beta": 0.9})

    r = compute_fair_value(db, asset)
    assert r is not None
    assert r.sector_class == "financial"
    assert r.graham_fair_value is None
    assert r.dcf_base is None
    if r.multiples.get("pvp") is not None:
        assert r.consolidated_fair_value == pytest.approx(r.multiples["pvp"])


def test_compute_fair_value_without_fundamentals_returns_none(db):
    asset = Asset(ticker="NODATA3", name="Sem dado", type="STOCK")
    db.add(asset)
    db.commit()
    assert compute_fair_value(db, asset) is None


def test_compute_fair_value_skips_non_stock_types(db):
    asset = Asset(ticker="FUND11", name="Fundo", type="FII")
    db.add(asset)
    db.commit()
    assert compute_fair_value(db, asset) is None


def test_compute_and_persist_writes_snapshot(db, enable_yahoo):
    _seed_selic(db)
    asset = _make_asset(db, ticker="PERS3", is_financial=False, sector="Saúde")
    _seed_sector_peers(db, "Saúde")
    enable_yahoo(
        {"currentPrice": 8.0, "beta": 1.1, "freeCashflow": 50_000.0, "sharesOutstanding": 100_000.0}
    )

    row = compute_and_persist(db, asset)
    db.commit()
    assert row is not None
    assert isinstance(row, CompanyValuation)
    assert row.as_of == date.today()

    loaded = load_valuations(db, [asset.id]).get(asset.id)
    assert loaded is not None
    assert loaded.id == row.id
    assert loaded.margin_of_safety_band is not None
