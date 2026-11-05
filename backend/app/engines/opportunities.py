"""Matriz de Oportunidades — cruza valor justo (§18), consenso de analistas
(§19), presença em carteiras monitoradas e Fundamental Score (§14) num único
lugar. NÃO introduz fórmula nova de nenhum desses pilares — só combina o que já
existe com regras de classificação transparentes. Ver docs/01-metodologia.md §20.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Limiares de classificação (configuráveis) — nenhum é um "score" inventado,
# só regras de corte sobre indicadores já calculados em outros módulos.
DISCOUNT_SIGNAL_PCT = 20.0  # desconto (valuation OU consenso) considerado relevante
GOOD_FUNDAMENTALS_SCORE = 60.0  # Fundamental Score (§14) considerado "bom"
PREMIUM_SIGNAL_PCT = -10.0  # negociando acima do valor/alvo o suficiente p/ alerta
WIDE_HOLDING_COUNT = 2  # nº de carteiras monitoradas p/ considerar "amplamente recomendado"

Classification = str
OPPORTUNITY: Classification = "Oportunidade"
MONITOR: Classification = "Monitorar"
REVIEW_PRICE: Classification = "Avaliar preço"
NO_SIGNAL: Classification = "Sem sinal"


@dataclass(slots=True)
class PortfolioHolding:
    portfolio_id: int
    portfolio_name: str
    kind: str  # minha_carteira | modelo | consultor
    weight_pct: float


@dataclass(slots=True)
class OpportunityRow:
    ticker: str
    name: str
    sector: str | None
    price: float | None

    margin_of_safety_pct: float | None  # valor justo (§18)
    margin_of_safety_band: str | None
    discount_vs_median_pct: float | None  # consenso de analistas (§19) — vs. alvo MEDIANO, mais
    # robusto a outliers de um único analista do que a média (ver §19.1 em 01-metodologia.md)
    discount_band: str | None
    recommendation_label: str | None
    n_analysts: int | None
    reliability: str | None

    fundamental_score: float | None

    holdings: list[PortfolioHolding] = field(default_factory=list)

    classification: Classification = NO_SIGNAL
    classification_reasons: list[str] = field(default_factory=list)

    @property
    def n_portfolios(self) -> int:
        return len(self.holdings)

    @property
    def held_by_own(self) -> bool:
        return any(h.kind == "minha_carteira" for h in self.holdings)

    @property
    def held_by_model(self) -> bool:
        return any(h.kind == "modelo" for h in self.holdings)

    @property
    def n_consultant_holdings(self) -> int:
        return sum(1 for h in self.holdings if h.kind == "consultor")


def best_discount(row: OpportunityRow) -> float | None:
    """Maior sinal de desconto disponível entre valuation e consenso — os dois
    pilares usam bases diferentes (valor justo calculado vs. preço-alvo MEDIANO
    de mercado, mais robusto a outliers de um único analista do que a média);
    aqui só pega o que houver, sem misturar os números."""
    candidates = [
        v for v in (row.margin_of_safety_pct, row.discount_vs_median_pct) if v is not None
    ]
    return max(candidates) if candidates else None


def classify(row: OpportunityRow) -> tuple[Classification, list[str]]:
    discount = best_discount(row)
    good_fundamentals = (
        row.fundamental_score is not None and row.fundamental_score >= GOOD_FUNDAMENTALS_SCORE
    )
    widely_held = row.n_portfolios >= WIDE_HOLDING_COUNT
    reasons: list[str] = []

    if discount is None and row.fundamental_score is None:
        return NO_SIGNAL, ["sem valor justo, consenso ou fundamentos calculados para este ativo"]

    if discount is not None and discount <= PREMIUM_SIGNAL_PCT and widely_held:
        reasons.append(
            f"negocia acima do valor/alvo ({discount:.1f}%) mas está em "
            f"{row.n_portfolios} carteiras monitoradas"
        )
        return REVIEW_PRICE, reasons

    if discount is not None and discount >= DISCOUNT_SIGNAL_PCT:
        if good_fundamentals:
            reasons.append(
                f"desconto de {discount:.1f}% com Fundamental Score {row.fundamental_score:.0f}"
            )
            if widely_held:
                reasons.append(f"presente em {row.n_portfolios} carteiras monitoradas")
            return OPPORTUNITY, reasons
        reasons.append(
            f"desconto de {discount:.1f}%, mas fundamentos insuficientes ou não calculados"
        )
        return MONITOR, reasons

    if discount is not None:
        reasons.append(
            f"desconto de {discount:.1f}% — abaixo do limiar de {DISCOUNT_SIGNAL_PCT:.0f}%"
        )
        return MONITOR, reasons

    reasons.append("sem valor justo nem consenso calculados — só Fundamental Score disponível")
    return MONITOR if good_fundamentals else NO_SIGNAL, reasons


def build_row(
    *,
    ticker: str,
    name: str,
    sector: str | None,
    price: float | None,
    margin_of_safety_pct: float | None,
    margin_of_safety_band: str | None,
    discount_vs_median_pct: float | None,
    discount_band: str | None,
    recommendation_label: str | None,
    n_analysts: int | None,
    reliability: str | None,
    fundamental_score: float | None,
    holdings: list[PortfolioHolding],
) -> OpportunityRow:
    row = OpportunityRow(
        ticker=ticker,
        name=name,
        sector=sector,
        price=price,
        margin_of_safety_pct=margin_of_safety_pct,
        margin_of_safety_band=margin_of_safety_band,
        discount_vs_median_pct=discount_vs_median_pct,
        discount_band=discount_band,
        recommendation_label=recommendation_label,
        n_analysts=n_analysts,
        reliability=reliability,
        fundamental_score=fundamental_score,
        holdings=holdings,
    )
    row.classification, row.classification_reasons = classify(row)
    return row
