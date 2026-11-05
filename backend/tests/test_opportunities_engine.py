"""Testes puros do engine da Matriz de Oportunidades (regras de classificação)."""

from __future__ import annotations

from app.engines.opportunities import (
    MONITOR,
    NO_SIGNAL,
    OPPORTUNITY,
    REVIEW_PRICE,
    PortfolioHolding,
    build_row,
)


def _row(**overrides):
    base = {
        "ticker": "TEST3",
        "name": "Teste SA",
        "sector": "Tecnologia",
        "price": 10.0,
        "margin_of_safety_pct": None,
        "margin_of_safety_band": None,
        "discount_vs_median_pct": None,
        "discount_band": None,
        "recommendation_label": None,
        "n_analysts": None,
        "reliability": None,
        "fundamental_score": None,
        "holdings": [],
    }
    base.update(overrides)
    return build_row(**base)


def test_opportunity_requires_discount_and_good_fundamentals():
    r = _row(margin_of_safety_pct=30.0, fundamental_score=70.0)
    assert r.classification == OPPORTUNITY
    assert "70" in r.classification_reasons[0]


def test_discount_without_fundamentals_is_monitor():
    r = _row(margin_of_safety_pct=30.0, fundamental_score=40.0)
    assert r.classification == MONITOR


def test_small_discount_is_monitor():
    r = _row(margin_of_safety_pct=5.0, fundamental_score=80.0)
    assert r.classification == MONITOR


def test_premium_widely_held_is_review_price():
    holdings = [
        PortfolioHolding(1, "Minha Carteira", "minha_carteira", 10.0),
        PortfolioHolding(2, "Carteira Quantitativa Ótima", "modelo", 8.0),
    ]
    r = _row(discount_vs_median_pct=-15.0, holdings=holdings)
    assert r.classification == REVIEW_PRICE


def test_premium_single_holding_is_not_review_price():
    holdings = [PortfolioHolding(1, "Minha Carteira", "minha_carteira", 10.0)]
    r = _row(discount_vs_median_pct=-15.0, holdings=holdings)
    assert r.classification != REVIEW_PRICE


def test_no_signal_without_any_data():
    r = _row()
    assert r.classification == NO_SIGNAL


def test_uses_best_discount_between_valuation_and_consensus():
    r = _row(margin_of_safety_pct=5.0, discount_vs_median_pct=25.0, fundamental_score=65.0)
    assert r.classification == OPPORTUNITY


def test_holding_helpers():
    holdings = [
        PortfolioHolding(1, "Minha Carteira", "minha_carteira", 10.0),
        PortfolioHolding(2, "Carteira Quantitativa Ótima", "modelo", 8.0),
        PortfolioHolding(3, "XP (11/2025)", "consultor", 12.0),
        PortfolioHolding(4, "BTG (11/2025)", "consultor", 9.0),
    ]
    r = _row(holdings=holdings)
    assert r.n_portfolios == 4
    assert r.held_by_own is True
    assert r.held_by_model is True
    assert r.n_consultant_holdings == 2
