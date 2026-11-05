"""ValuationEngine — Graham Number, Owner Earnings, DCF (3 cenários), Reverse DCF
e valor justo por múltiplos setoriais. Fórmulas: docs/01-metodologia.md §18.

Tudo aqui é cálculo puro (sem I/O) e determinístico — fácil de testar. A
orquestração (buscar fundamentos, preço, Yahoo, Selic) fica em
``app.services.valuation``.

Princípios (docs/00-visao-geral.md): nunca inventar dado ausente — toda função
retorna ``None`` quando falta o insumo, em vez de aproximar silenciosamente.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

GRAHAM_MULTIPLIER = 22.5
DEFAULT_TAX_RATE = 0.34


# --------------------------------------------------------------------------- #
# Graham Number
# --------------------------------------------------------------------------- #
def graham_number(eps: float | None, bvps: float | None) -> float | None:
    """sqrt(22.5 × LPA × VPA). Só definido para LPA e VPA positivos (empresa
    lucrativa com patrimônio positivo) — Graham não se aplica a prejuízo."""
    if eps is None or bvps is None or eps <= 0 or bvps <= 0:
        return None
    return math.sqrt(GRAHAM_MULTIPLIER * eps * bvps)


# --------------------------------------------------------------------------- #
# Owner Earnings (proxy via FCF reportado — ver nota de metodologia)
# --------------------------------------------------------------------------- #
def owner_earnings_yield(owner_earnings: float | None, market_cap: float | None) -> float | None:
    if owner_earnings is None or market_cap is None or market_cap <= 0:
        return None
    return owner_earnings / market_cap


# --------------------------------------------------------------------------- #
# Custo de capital (CAPM simplificado + WACC)
# --------------------------------------------------------------------------- #
def capm_cost_of_equity(
    risk_free: float | None, beta: float | None, equity_risk_premium: float
) -> float | None:
    if risk_free is None or beta is None:
        return None
    return risk_free + beta * equity_risk_premium


def estimate_wacc(
    cost_of_equity: float | None,
    cost_of_debt: float | None,
    market_cap: float | None,
    total_debt: float | None,
    tax_rate: float = DEFAULT_TAX_RATE,
) -> float | None:
    """Blend de Ke e Kd pelo peso de mercado (equity) e dívida bruta."""
    if cost_of_equity is None or market_cap is None or market_cap <= 0:
        return None
    debt = total_debt or 0.0
    total_capital = market_cap + debt
    if total_capital <= 0:
        return cost_of_equity
    we = market_cap / total_capital
    wd = debt / total_capital
    kd_after_tax = (cost_of_debt or 0.0) * (1 - tax_rate)
    return we * cost_of_equity + wd * kd_after_tax


# --------------------------------------------------------------------------- #
# DCF (3 cenários) e Reverse DCF
# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class DcfInputs:
    fcf0: float  # fluxo de caixa livre do último exercício (base da projeção)
    wacc: float
    terminal_growth: float
    years: int
    shares_outstanding: float
    net_debt: float = 0.0


def _project_fcf(fcf0: float, growth: float, years: int) -> list[float]:
    return [fcf0 * (1 + growth) ** i for i in range(1, years + 1)]


def dcf_fair_value_per_share(inputs: DcfInputs, growth: float) -> float | None:
    """Fluxo de caixa descontado com valor terminal (Gordon growth).

    Projeta o FCF a partir de ``fcf0`` à taxa ``growth`` por ``years`` anos,
    desconta a ``wacc`` e soma o valor terminal perpetuando ``terminal_growth``.
    Retorna o valor justo por ação (valor do equity / ações em circulação).
    """
    if inputs.fcf0 is None or inputs.fcf0 <= 0:
        return None
    if inputs.wacc is None or inputs.wacc <= inputs.terminal_growth:
        return None  # WACC precisa exceder g na perpetuidade, senão diverge
    if not inputs.shares_outstanding or inputs.shares_outstanding <= 0:
        return None

    flows = _project_fcf(inputs.fcf0, growth, inputs.years)
    pv_flows = sum(f / (1 + inputs.wacc) ** i for i, f in enumerate(flows, start=1))
    terminal_value = (
        flows[-1] * (1 + inputs.terminal_growth) / (inputs.wacc - inputs.terminal_growth)
    )
    pv_terminal = terminal_value / (1 + inputs.wacc) ** inputs.years

    enterprise_value = pv_flows + pv_terminal
    equity_value = enterprise_value - (inputs.net_debt or 0.0)
    if equity_value <= 0:
        return None
    return equity_value / inputs.shares_outstanding


def reverse_dcf_implied_growth(
    inputs: DcfInputs,
    price: float | None,
    lo: float = -0.30,
    hi: float = 0.50,
    tol: float = 1e-4,
    max_iter: int = 60,
) -> float | None:
    """Busca binária pelo crescimento ``g`` tal que o DCF(g) = preço atual.

    Responde: "que crescimento de FCF o mercado está precificando hoje?".
    Retorna ``None`` se o preço estiver fora do intervalo plausível
    [-30%, +50%] a.a. — nesses casos a resposta seria pouco confiável.
    """
    if price is None or price <= 0:
        return None
    v_lo = dcf_fair_value_per_share(inputs, lo)
    v_hi = dcf_fair_value_per_share(inputs, hi)
    if v_lo is None or v_hi is None or v_lo > price or v_hi < price:
        return None
    for _ in range(max_iter):
        mid = (lo + hi) / 2
        v_mid = dcf_fair_value_per_share(inputs, mid)
        if v_mid is None:
            return None
        if abs(v_mid - price) < tol * price:
            return mid
        if v_mid < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# --------------------------------------------------------------------------- #
# Valor justo por múltiplos (comparação setorial — ver nota de metodologia)
# --------------------------------------------------------------------------- #
def multiples_fair_value(
    eps: float | None,
    bvps: float | None,
    ebitda: float | None,
    net_debt: float | None,
    shares_outstanding: float | None,
    sector_median_pl: float | None,
    sector_median_pvp: float | None,
    sector_median_ev_ebitda: float | None,
) -> dict[str, float]:
    """Valor justo por ação implícito em cada múltiplo mediano do setor."""
    out: dict[str, float] = {}
    if eps and eps > 0 and sector_median_pl and sector_median_pl > 0:
        out["pl"] = eps * sector_median_pl
    if bvps and bvps > 0 and sector_median_pvp and sector_median_pvp > 0:
        out["pvp"] = bvps * sector_median_pvp
    if (
        ebitda
        and ebitda > 0
        and sector_median_ev_ebitda
        and sector_median_ev_ebitda > 0
        and shares_outstanding
        and shares_outstanding > 0
    ):
        ev = ebitda * sector_median_ev_ebitda
        equity_value = ev - (net_debt or 0.0)
        if equity_value > 0:
            out["ev_ebitda"] = equity_value / shares_outstanding
    return out


# --------------------------------------------------------------------------- #
# Margem de segurança e consolidação
# --------------------------------------------------------------------------- #
_BANDS: tuple[tuple[float, str], ...] = (
    (0.40, "Desconto elevado"),
    (0.30, "Desconto muito atrativo"),
    (0.20, "Desconto interessante"),
    (0.10, "Desconto moderado"),
    (0.0, "Próximo do valor justo"),
)


def margin_of_safety(
    fair_value: float | None, price: float | None
) -> tuple[float | None, str | None]:
    """(margem_%, categoria) — docs/00-visao-geral.md §8."""
    if fair_value is None or price is None or fair_value <= 0:
        return None, None
    pct = (fair_value - price) / fair_value
    band = "Acima do valor justo"
    for threshold, label in _BANDS:
        if pct > threshold:
            band = label
            break
    return round(pct * 100, 2), band


def consolidate_fair_value(
    is_financial: bool,
    graham: float | None,
    dcf_base: float | None,
    multiples: dict[str, float],
) -> float | None:
    """Preço justo consolidado (docs/00-visao-geral.md §4.6).

    Bancos e seguradoras: só P/VP setorial (ROE/custo de capital já embutidos
    no múltiplo; DCF/Graham não se aplicam bem a balanços financeiros).
    Demais setores: média simples dos métodos disponíveis (Graham, DCF cenário
    base, múltiplos P/L e EV/EBITDA) — não indiscriminado, mas sem inventar
    pesos "ótimos" sem base; documentado como simplificação.
    """
    if is_financial:
        return multiples.get("pvp")
    candidates = [
        v
        for v in [graham, dcf_base, multiples.get("pl"), multiples.get("ev_ebitda")]
        if v and v > 0
    ]
    if not candidates:
        return None
    return sum(candidates) / len(candidates)
