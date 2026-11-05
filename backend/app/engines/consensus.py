"""Consenso de mercado (analistas) e preço justo estatístico — Módulos 1-3.

Fonte: preços-alvo e recomendações agregados do Yahoo Finance (não-oficial).
IMPORTANTE — limitação de dado, não de cálculo: o Yahoo só expõe os
AGREGADOS (média, mediana, máx., mín., nº de analistas) e a contagem de
recomendações por período. NÃO expõe os valores individuais de cada analista
nem a instituição responsável. Por isso este módulo NÃO calcula desvio-padrão
nem percentis reais (exigiriam a amostra completa) — usa a AMPLITUDE RELATIVA
`(alvo_max - alvo_min) / alvo_médio` como proxy transparente de dispersão,
documentado como tal (nunca apresentado como desvio-padrão).

Ver docs/01-metodologia.md §19 e docs/known-issues.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Bandas de desconto/prêmio sobre o preço-alvo (configurável).
DISCOUNT_BANDS: list[tuple[float, float | None, str]] = [
    (40.0, None, "Desconto extremo"),
    (25.0, 40.0, "Desconto relevante"),
    (10.0, 25.0, "Desconto moderado"),
    (-10.0, 10.0, "Próximo do preço justo"),
    (-25.0, -10.0, "Prêmio moderado"),
    (None, -25.0, "Prêmio elevado"),
]

# recommendationMean do Yahoo: 1 = strong buy ... 5 = strong sell.
_RECO_BANDS: list[tuple[float, float, str]] = [
    (1.0, 1.5, "Compra forte"),
    (1.5, 2.5, "Compra"),
    (2.5, 3.5, "Neutro"),
    (3.5, 4.5, "Venda"),
    (4.5, 5.01, "Venda forte"),
]


@dataclass(slots=True)
class RecommendationCounts:
    period: str
    strong_buy: int
    buy: int
    hold: int
    sell: int
    strong_sell: int

    @property
    def total(self) -> int:
        return self.strong_buy + self.buy + self.hold + self.sell + self.strong_sell

    def distribution_pct(self) -> dict[str, float]:
        t = self.total
        if t == 0:
            return {}
        return {
            "strong_buy": round(self.strong_buy / t * 100, 1),
            "buy": round(self.buy / t * 100, 1),
            "hold": round(self.hold / t * 100, 1),
            "sell": round(self.sell / t * 100, 1),
            "strong_sell": round(self.strong_sell / t * 100, 1),
        }


@dataclass(slots=True)
class ConsensusResult:
    price: float
    target_mean: float | None
    target_median: float | None
    target_high: float | None
    target_low: float | None
    n_analysts: int | None
    recommendation_mean: float | None
    recommendation_label: str | None
    discount_vs_mean_pct: float | None = None
    discount_vs_median_pct: float | None = None
    discount_vs_high_pct: float | None = None
    discount_vs_low_pct: float | None = None
    discount_band: str | None = None
    relative_range_pct: float | None = None  # proxy de dispersão — NÃO é CV real
    mean_median_gap_pct: float | None = None
    reliability: str = "insuficiente"
    reliability_reasons: list[str] = field(default_factory=list)
    current_distribution: RecommendationCounts | None = None
    trend: list[RecommendationCounts] = field(default_factory=list)


def discount_pct(target: float | None, price: float) -> float | None:
    """(alvo/preço - 1) × 100 — positivo = negociando abaixo do alvo."""
    if target is None or price is None or price <= 0:
        return None
    return round((target / price - 1) * 100, 2)


def classify_discount(pct: float | None) -> str | None:
    if pct is None:
        return None
    for lo, hi, label in DISCOUNT_BANDS:
        if lo is not None and hi is not None and lo <= pct < hi:
            return label
        if lo is None and pct < hi:  # type: ignore[operator]
            return label
        if hi is None and pct >= lo:  # type: ignore[operator]
            return label
    return None


def classify_recommendation(mean: float | None) -> str | None:
    if mean is None:
        return None
    for lo, hi, label in _RECO_BANDS:
        if lo <= mean < hi:
            return label
    return None


def relative_range_pct(high: float | None, low: float | None, mean: float | None) -> float | None:
    if high is None or low is None or not mean:
        return None
    return round((high - low) / mean * 100, 1)


def reliability(
    n_analysts: int | None, rel_range_pct: float | None, mean: float | None, median: float | None
) -> tuple[str, list[str]]:
    """Qualidade do consenso — não é estatística formal, é uma heurística
    transparente (nº de analistas + dispersão + divergência média/mediana)."""
    reasons: list[str] = []
    if not n_analysts or n_analysts < 3:
        reasons.append(f"apenas {n_analysts or 0} analista(s) — amostra insuficiente")
        return "insuficiente", reasons

    gap = None
    if mean and median:
        gap = abs(mean - median) / mean * 100
        if gap > 15:
            reasons.append(f"média e mediana divergem {gap:.0f}%")

    wide = rel_range_pct is not None and rel_range_pct > 80
    if wide:
        reasons.append(f"amplitude dos alvos muito alta ({rel_range_pct:.0f}%)")

    if n_analysts >= 10 and not wide and (gap is None or gap <= 15):
        return "alta", reasons
    if n_analysts >= 6 and not wide:
        return "moderada", reasons
    if n_analysts >= 3:
        return "baixa", reasons or ["poucos analistas e/ou alta dispersão"]
    return "insuficiente", reasons  # pragma: no cover — coberto pelo early-return acima


def mean_median_gap_pct(mean: float | None, median: float | None) -> float | None:
    if not mean or median is None:
        return None
    return round((mean - median) / mean * 100, 1)


def build_consensus(
    price: float,
    *,
    target_mean: float | None,
    target_median: float | None,
    target_high: float | None,
    target_low: float | None,
    n_analysts: int | None,
    recommendation_mean: float | None,
    trend_rows: list[RecommendationCounts],
) -> ConsensusResult:
    rel_range = relative_range_pct(target_high, target_low, target_mean)
    rel, reasons = reliability(n_analysts, rel_range, target_mean, target_median)
    return ConsensusResult(
        price=price,
        target_mean=target_mean,
        target_median=target_median,
        target_high=target_high,
        target_low=target_low,
        n_analysts=n_analysts,
        recommendation_mean=recommendation_mean,
        recommendation_label=classify_recommendation(recommendation_mean),
        discount_vs_mean_pct=discount_pct(target_mean, price),
        discount_vs_median_pct=discount_pct(target_median, price),
        discount_vs_high_pct=discount_pct(target_high, price),
        discount_vs_low_pct=discount_pct(target_low, price),
        discount_band=classify_discount(discount_pct(target_mean, price)),
        relative_range_pct=rel_range,
        mean_median_gap_pct=mean_median_gap_pct(target_mean, target_median),
        reliability=rel,
        reliability_reasons=reasons,
        current_distribution=trend_rows[0] if trend_rows else None,
        trend=trend_rows,
    )
