"""Testes puros do ConsensusEngine (preço-alvo, desconto/prêmio, confiabilidade)."""

from __future__ import annotations

import pytest

from app.engines.consensus import (
    RecommendationCounts,
    build_consensus,
    classify_discount,
    classify_recommendation,
    discount_pct,
    relative_range_pct,
    reliability,
)


def test_discount_pct_positive_means_below_target():
    assert discount_pct(40.0, 30.0) == pytest.approx(33.33, abs=0.01)


def test_discount_pct_negative_means_above_target():
    assert discount_pct(25.0, 30.0) == pytest.approx(-16.67, abs=0.01)


def test_discount_pct_none_inputs():
    assert discount_pct(None, 30.0) is None
    assert discount_pct(40.0, 0.0) is None


@pytest.mark.parametrize(
    "pct,expected",
    [
        (50, "Desconto extremo"),
        (40, "Desconto extremo"),
        (30, "Desconto relevante"),
        (15, "Desconto moderado"),
        (5, "Próximo do preço justo"),
        (-5, "Próximo do preço justo"),
        (-15, "Prêmio moderado"),
        (-30, "Prêmio elevado"),
    ],
)
def test_classify_discount_bands(pct, expected):
    assert classify_discount(pct) == expected


def test_classify_discount_none():
    assert classify_discount(None) is None


@pytest.mark.parametrize(
    "mean,expected",
    [
        (1.0, "Compra forte"),
        (1.4, "Compra forte"),
        (2.0, "Compra"),
        (3.0, "Neutro"),
        (4.0, "Venda"),
        (4.8, "Venda forte"),
    ],
)
def test_classify_recommendation(mean, expected):
    assert classify_recommendation(mean) == expected


def test_relative_range_pct():
    assert relative_range_pct(72.0, 55.0, 60.96) == pytest.approx(27.9, abs=0.1)
    assert relative_range_pct(None, 55.0, 60.0) is None


def test_reliability_insufficient_below_three_analysts():
    label, reasons = reliability(2, 10.0, 50.0, 48.0)
    assert label == "insuficiente"
    assert reasons


def test_reliability_high_with_many_analysts_and_low_dispersion():
    label, reasons = reliability(12, 20.0, 50.0, 49.0)
    assert label == "alta"


def test_reliability_low_with_wide_range():
    label, _ = reliability(4, 95.0, 50.0, 40.0)
    assert label == "baixa"


def test_build_consensus_full():
    trend = [RecommendationCounts("0m", 4, 8, 1, 0, 0)]
    r = build_consensus(
        50.71,
        target_mean=60.96,
        target_median=60.25,
        target_high=72.0,
        target_low=55.0,
        n_analysts=12,
        recommendation_mean=1.46,
        trend_rows=trend,
    )
    assert r.discount_vs_mean_pct == pytest.approx(20.21, abs=0.01)
    assert r.discount_band == "Desconto moderado"
    assert r.recommendation_label == "Compra forte"
    assert r.reliability == "alta"
    assert r.current_distribution is not None
    assert r.current_distribution.total == 13


def test_build_consensus_without_targets_is_unreliable():
    r = build_consensus(
        10.0,
        target_mean=None,
        target_median=None,
        target_high=None,
        target_low=None,
        n_analysts=None,
        recommendation_mean=None,
        trend_rows=[],
    )
    assert r.discount_vs_mean_pct is None
    assert r.discount_band is None
    assert r.reliability == "insuficiente"
