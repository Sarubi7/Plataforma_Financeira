"""Testes do ValuationEngine (funções puras) — docs/01-metodologia.md §18."""

from __future__ import annotations

import math

import pytest

from app.engines.valuation import (
    DcfInputs,
    capm_cost_of_equity,
    consolidate_fair_value,
    dcf_fair_value_per_share,
    estimate_wacc,
    graham_number,
    margin_of_safety,
    multiples_fair_value,
    owner_earnings_yield,
    reverse_dcf_implied_growth,
)


# --------------------------------------------------------------------------- #
# Graham Number
# --------------------------------------------------------------------------- #
def test_graham_number_basic():
    assert graham_number(5.0, 20.0) == pytest.approx(math.sqrt(22.5 * 5.0 * 20.0))


@pytest.mark.parametrize(
    "eps,bvps", [(None, 20.0), (5.0, None), (-1.0, 20.0), (5.0, -1.0), (0, 20.0)]
)
def test_graham_number_requires_positive_inputs(eps, bvps):
    assert graham_number(eps, bvps) is None


# --------------------------------------------------------------------------- #
# Owner Earnings yield
# --------------------------------------------------------------------------- #
def test_owner_earnings_yield():
    assert owner_earnings_yield(1_000.0, 10_000.0) == pytest.approx(0.1)


def test_owner_earnings_yield_missing_inputs():
    assert owner_earnings_yield(None, 10_000.0) is None
    assert owner_earnings_yield(1_000.0, 0.0) is None


# --------------------------------------------------------------------------- #
# CAPM / WACC
# --------------------------------------------------------------------------- #
def test_capm_cost_of_equity():
    assert capm_cost_of_equity(0.10, 1.0, 0.055) == pytest.approx(0.155)
    assert capm_cost_of_equity(None, 1.0, 0.055) is None


def test_estimate_wacc_blends_equity_and_debt():
    # 100% equity -> WACC == Ke
    assert estimate_wacc(0.15, 0.10, market_cap=1_000.0, total_debt=0.0) == pytest.approx(0.15)
    # metade dívida, metade equity
    wacc = estimate_wacc(0.15, 0.10, market_cap=1_000.0, total_debt=1_000.0, tax_rate=0.34)
    kd_after_tax = 0.10 * (1 - 0.34)
    assert wacc == pytest.approx(0.5 * 0.15 + 0.5 * kd_after_tax)


def test_estimate_wacc_missing_equity_cost():
    assert estimate_wacc(None, 0.10, 1_000.0, 0.0) is None


# --------------------------------------------------------------------------- #
# DCF
# --------------------------------------------------------------------------- #
def _inputs(**overrides) -> DcfInputs:
    base = {
        "fcf0": 100.0,
        "wacc": 0.12,
        "terminal_growth": 0.03,
        "years": 5,
        "shares_outstanding": 100.0,
        "net_debt": 0.0,
    }
    base.update(overrides)
    return DcfInputs(**base)


def test_dcf_fair_value_positive_growth_increases_value():
    low = dcf_fair_value_per_share(_inputs(), growth=0.0)
    high = dcf_fair_value_per_share(_inputs(), growth=0.10)
    assert low is not None and high is not None
    assert high > low


def test_dcf_fair_value_wacc_must_exceed_terminal_growth():
    assert dcf_fair_value_per_share(_inputs(wacc=0.02, terminal_growth=0.03), growth=0.05) is None


def test_dcf_fair_value_requires_positive_fcf():
    assert dcf_fair_value_per_share(_inputs(fcf0=0.0), growth=0.05) is None
    assert dcf_fair_value_per_share(_inputs(fcf0=-10.0), growth=0.05) is None


def test_dcf_fair_value_net_debt_reduces_equity_value():
    with_debt = dcf_fair_value_per_share(_inputs(net_debt=500.0), growth=0.05)
    without_debt = dcf_fair_value_per_share(_inputs(net_debt=0.0), growth=0.05)
    assert with_debt < without_debt


def test_dcf_fair_value_manual_two_year_check():
    """Confere a fórmula à mão com um caso pequeno (2 anos, sem valor terminal
    isolado — soma PV dos fluxos + PV do valor terminal)."""
    inputs = DcfInputs(
        fcf0=100.0, wacc=0.10, terminal_growth=0.02, years=2, shares_outstanding=10.0
    )
    growth = 0.05
    f1 = 100.0 * 1.05
    f2 = 100.0 * 1.05**2
    pv1 = f1 / 1.10
    pv2 = f2 / 1.10**2
    terminal = f2 * 1.02 / (0.10 - 0.02)
    pv_terminal = terminal / 1.10**2
    expected_equity = pv1 + pv2 + pv_terminal
    expected_per_share = expected_equity / 10.0
    assert dcf_fair_value_per_share(inputs, growth) == pytest.approx(expected_per_share)


# --------------------------------------------------------------------------- #
# Reverse DCF
# --------------------------------------------------------------------------- #
def test_reverse_dcf_recovers_known_growth():
    inputs = _inputs()
    true_growth = 0.07
    price = dcf_fair_value_per_share(inputs, true_growth)
    implied = reverse_dcf_implied_growth(inputs, price)
    assert implied == pytest.approx(true_growth, abs=1e-3)


def test_reverse_dcf_out_of_range_returns_none():
    inputs = _inputs()
    assert reverse_dcf_implied_growth(inputs, price=1_000_000.0) is None
    assert reverse_dcf_implied_growth(inputs, price=None) is None


# --------------------------------------------------------------------------- #
# Múltiplos setoriais
# --------------------------------------------------------------------------- #
def test_multiples_fair_value_all_methods():
    out = multiples_fair_value(
        eps=5.0,
        bvps=20.0,
        ebitda=1_000.0,
        net_debt=200.0,
        shares_outstanding=100.0,
        sector_median_pl=10.0,
        sector_median_pvp=1.5,
        sector_median_ev_ebitda=8.0,
    )
    assert out["pl"] == pytest.approx(50.0)
    assert out["pvp"] == pytest.approx(30.0)
    # EV = 1000*8=8000; equity = 8000-200=7800; per share = 78
    assert out["ev_ebitda"] == pytest.approx(78.0)


def test_multiples_fair_value_skips_missing_medians():
    out = multiples_fair_value(
        eps=5.0,
        bvps=20.0,
        ebitda=1_000.0,
        net_debt=200.0,
        shares_outstanding=100.0,
        sector_median_pl=None,
        sector_median_pvp=1.5,
        sector_median_ev_ebitda=None,
    )
    assert "pl" not in out
    assert "ev_ebitda" not in out
    assert out["pvp"] == pytest.approx(30.0)


def test_multiples_fair_value_negative_equity_from_ev_is_dropped():
    out = multiples_fair_value(
        eps=None,
        bvps=None,
        ebitda=100.0,
        net_debt=10_000.0,
        shares_outstanding=10.0,
        sector_median_pl=None,
        sector_median_pvp=None,
        sector_median_ev_ebitda=1.0,
    )
    assert "ev_ebitda" not in out  # EV (100) - dívida (10000) < 0


# --------------------------------------------------------------------------- #
# Margem de segurança
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "fair,price,expected_band",
    [
        (100.0, 55.0, "Desconto elevado"),
        (100.0, 65.0, "Desconto muito atrativo"),
        (100.0, 75.0, "Desconto interessante"),
        (100.0, 85.0, "Desconto moderado"),
        (100.0, 95.0, "Próximo do valor justo"),
        (100.0, 120.0, "Acima do valor justo"),
    ],
)
def test_margin_of_safety_bands(fair, price, expected_band):
    pct, band = margin_of_safety(fair, price)
    assert band == expected_band
    assert pct == pytest.approx((fair - price) / fair * 100, abs=0.01)


def test_margin_of_safety_missing_inputs():
    assert margin_of_safety(None, 100.0) == (None, None)
    assert margin_of_safety(100.0, None) == (None, None)


# --------------------------------------------------------------------------- #
# Consolidação do valor justo
# --------------------------------------------------------------------------- #
def test_consolidate_financial_uses_only_pvp():
    v = consolidate_fair_value(
        True, graham=50.0, dcf_base=60.0, multiples={"pl": 40.0, "pvp": 30.0}
    )
    assert v == pytest.approx(30.0)


def test_consolidate_non_financial_averages_available_methods():
    v = consolidate_fair_value(False, graham=40.0, dcf_base=60.0, multiples={"pl": 50.0})
    assert v == pytest.approx((40.0 + 60.0 + 50.0) / 3)


def test_consolidate_returns_none_without_any_method():
    assert consolidate_fair_value(False, graham=None, dcf_base=None, multiples={}) is None
