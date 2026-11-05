"""Orquestra o ValuationEngine: busca fundamentos (CVM/Fundamentus), preço,
campos complementares do Yahoo (beta, FCF, dívida, consenso) e Selic — calcula
e persiste o snapshot de valor justo por ativo. Fórmulas: docs/01-metodologia.md §18.

Princípios: nunca inventa dado ausente (funções do engine retornam ``None`` e
aqui simplesmente não preenchemos o campo); toda saída carrega as fontes usadas
em ``inputs_json`` para a explicabilidade ("Como foi calculado?").
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import METHODOLOGY_VERSION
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
from app.providers.base import DataNotFound, ProviderUnavailable
from app.providers.registry import get_registry
from app.providers.yahoo import YahooFinanceProvider
from app.services.fundamentals import load_fundamentals

# --------------------------------------------------------------------------- #
# Premissas padrão (editáveis via API no DCF sob demanda) — ver docs/01-metodologia.md §18
# --------------------------------------------------------------------------- #
EQUITY_RISK_PREMIUM = 0.055  # prêmio de risco de ações sobre a renda fixa BR — simplificação
DEFAULT_CREDIT_SPREAD = 0.03  # spread de crédito sobre a Selic p/ custo da dívida — aproximação
DEFAULT_TERMINAL_GROWTH = 0.03  # crescimento na perpetuidade — ~ meta de inflação
DEFAULT_PROJECTION_YEARS = 5
DEFAULT_GROWTH_SCENARIOS = {"bear": -0.02, "base": 0.04, "bull": 0.10}

_SCREENABLE_UNIVERSE_TYPES = ("STOCK", "UNIT")


def _yahoo_provider() -> YahooFinanceProvider | None:
    for p in get_registry().market_chain():
        if isinstance(p, YahooFinanceProvider):
            return p
    return None


@dataclass(slots=True)
class FairValueResult:
    asset: Asset
    as_of: date
    sector_class: str
    price: float | None
    graham_fair_value: float | None
    owner_earnings: float | None
    owner_earnings_yield: float | None
    wacc: float | None
    terminal_growth: float | None
    dcf_bear: float | None
    dcf_base: float | None
    dcf_bull: float | None
    reverse_dcf_growth: float | None
    multiples: dict[str, float]
    consolidated_fair_value: float | None
    margin_of_safety_pct: float | None
    margin_of_safety_band: str | None
    confidence: str
    inputs: dict


def _risk_free_annual(db: Session) -> float | None:
    """Selic meta anual (taxa livre de risco p/ CAPM/WACC) — mais estável que
    o CDI diário para esse uso. Fonte: BACEN SGS (oficial)."""
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == "SELIC_META"))
    if ind is None:
        return None
    last = db.scalar(
        select(MarketIndicatorHistory.value)
        .where(MarketIndicatorHistory.indicator_id == ind.id)
        .order_by(MarketIndicatorHistory.ref_date.desc())
        .limit(1)
    )
    return (last / 100.0) if last is not None else None


def _sector_medians(
    db: Session, sector: str | None, exclude_asset_id: int
) -> dict[str, float | None]:
    """Mediana setorial de P/L, P/VP e EV/EBITDA (cross-section do universo com
    dado disponível) — usada como múltiplo "comparável" na falta de uma série
    histórica própria com preço casado por data (ver nota de metodologia §18)."""
    if sector is None:
        return {"pl": None, "pvp": None, "ev_ebitda": None}
    rows = db.execute(
        select(CompanyFundamentals.pl, CompanyFundamentals.pvp, CompanyFundamentals.ev_ebitda)
        .join(Asset, Asset.id == CompanyFundamentals.asset_id)
        .join(Company, Company.id == Asset.company_id)
        .where(Company.sector == sector, Asset.id != exclude_asset_id, Asset.is_active.is_(True))
    ).all()

    def _median(values: list[float]) -> float | None:
        vs = sorted(v for v in values if v is not None and v > 0)
        n = len(vs)
        if n < 3:  # amostra pequena demais p/ ser representativa
            return None
        mid = n // 2
        return vs[mid] if n % 2 else (vs[mid - 1] + vs[mid]) / 2

    pls = [r[0] for r in rows]
    pvps = [r[1] for r in rows]
    evs = [r[2] for r in rows]
    return {"pl": _median(pls), "pvp": _median(pvps), "ev_ebitda": _median(evs)}


def _ebitda_ttm(f: CompanyFundamentals) -> float | None:
    if f.revenue_ttm is not None and f.ebitda_margin is not None:
        return f.revenue_ttm * f.ebitda_margin
    return None


def compute_fair_value(
    db: Session,
    asset: Asset,
    *,
    growth_scenarios: dict[str, float] | None = None,
    terminal_growth: float = DEFAULT_TERMINAL_GROWTH,
    projection_years: int = DEFAULT_PROJECTION_YEARS,
) -> FairValueResult | None:
    """Calcula o valor justo de ``asset``. Não persiste — ver ``compute_and_persist``."""
    if asset.type not in _SCREENABLE_UNIVERSE_TYPES:
        return None  # Graham/DCF/múltiplos não se aplicam a FII/ETF/BDR (ver known-issues.md)

    f = load_fundamentals(db, [asset.id]).get(asset.id)
    price_row = db.get(AssetPriceLatest, asset.id)
    price = price_row.price if price_row else None
    if f is None or price is None:
        return None

    is_financial = bool(asset.company and asset.company.is_financial)
    sector_class = "financial" if is_financial else "non_financial"
    scenarios = growth_scenarios or DEFAULT_GROWTH_SCENARIOS

    yahoo_vals: dict = {}
    yahoo_error: str | None = None
    symbol = asset.yahoo_symbol or f"{asset.ticker}.SA"
    provider = _yahoo_provider()
    if provider is None:
        yahoo_error = "YahooFinanceProvider desabilitado (PIF_PROVIDER_YAHOO_ENABLED)."
    else:
        try:
            yahoo_vals = provider.get_valuation_fields(symbol)
        except (ProviderUnavailable, DataNotFound) as exc:
            yahoo_error = str(exc)

    # LPA/VPA: o cálculo próprio (internal_calc, CVM) ainda não deriva estes dois
    # campos por ação (ver app/engines/fundamental_data.py) — cai para o Yahoo
    # (trailingEps/bookValue, não-oficial) quando ausentes. Documentado em `explain`.
    eps = f.lpa if f.lpa is not None else yahoo_vals.get("trailingEps")
    bvps = f.vpa if f.vpa is not None else yahoo_vals.get("bookValue")
    eps_bvps_from_yahoo = f.lpa is None or f.vpa is None
    graham = None if is_financial else graham_number(eps, bvps)

    fcf0 = yahoo_vals.get("freeCashflow")
    market_cap = (
        f.market_cap or yahoo_vals.get("marketCap") or (price_row.market_cap if price_row else None)
    )
    oe_yield = owner_earnings_yield(fcf0, market_cap)

    risk_free = _risk_free_annual(db)
    beta = yahoo_vals.get("beta")
    cost_of_equity = capm_cost_of_equity(risk_free, beta, EQUITY_RISK_PREMIUM)
    total_debt = yahoo_vals.get("totalDebt") or f.gross_debt
    cost_of_debt = (risk_free + DEFAULT_CREDIT_SPREAD) if risk_free is not None else None
    wacc = estimate_wacc(cost_of_equity, cost_of_debt, market_cap, total_debt)

    net_debt = f.net_debt
    if net_debt is None and yahoo_vals.get("totalDebt") is not None:
        net_debt = yahoo_vals["totalDebt"] - (yahoo_vals.get("totalCash") or 0.0)
    shares_outstanding = f.shares_outstanding or yahoo_vals.get("sharesOutstanding")

    dcf_values: dict[str, float | None] = {"bear": None, "base": None, "bull": None}
    reverse_growth = None
    if not is_financial and fcf0 and fcf0 > 0 and wacc and shares_outstanding:
        dcf_inputs = DcfInputs(
            fcf0=fcf0,
            wacc=wacc,
            terminal_growth=terminal_growth,
            years=projection_years,
            shares_outstanding=shares_outstanding,
            net_debt=net_debt or 0.0,
        )
        for label, g in scenarios.items():
            dcf_values[label] = dcf_fair_value_per_share(dcf_inputs, g)
        reverse_growth = reverse_dcf_implied_growth(dcf_inputs, price)

    sector = asset.company.sector if asset.company else None
    medians = _sector_medians(db, sector, asset.id)
    ebitda = _ebitda_ttm(f) or yahoo_vals.get("ebitda")
    multiples = multiples_fair_value(
        eps,
        bvps,
        ebitda,
        net_debt,
        shares_outstanding,
        medians["pl"],
        medians["pvp"],
        medians["ev_ebitda"],
    )

    consolidated = consolidate_fair_value(is_financial, graham, dcf_values["base"], multiples)
    ms_pct, ms_band = margin_of_safety(consolidated, price)

    methods_ok = sum(
        1
        for v in [
            graham,
            dcf_values["base"],
            multiples.get("pl"),
            multiples.get("ev_ebitda"),
            multiples.get("pvp"),
        ]
        if v is not None
    )
    confidence = "high" if methods_ok >= 2 else "medium" if methods_ok == 1 else "low"

    inputs = {
        "fundamentals_source": f.source_key,
        "fundamentals_as_of": f.ref_date.isoformat() if f.ref_date else None,
        "eps": eps,
        "bvps": bvps,
        "eps_bvps_from_yahoo": eps_bvps_from_yahoo,
        "ebitda_ttm": ebitda,
        "net_debt": net_debt,
        "shares_outstanding": shares_outstanding,
        "market_cap": market_cap,
        "risk_free_annual": risk_free,
        "risk_free_label": "Selic meta (BACEN)",
        "beta": beta,
        "cost_of_equity": cost_of_equity,
        "cost_of_debt": cost_of_debt,
        "equity_risk_premium": EQUITY_RISK_PREMIUM,
        "sector": sector,
        "sector_median_pl": medians["pl"],
        "sector_median_pvp": medians["pvp"],
        "sector_median_ev_ebitda": medians["ev_ebitda"],
        "growth_scenarios": scenarios,
        "terminal_growth": terminal_growth,
        "projection_years": projection_years,
        "yahoo_source_ok": not yahoo_error,
        "yahoo_error": yahoo_error,
        "yahoo_symbol": symbol,
    }

    result = FairValueResult(
        asset=asset,
        as_of=date.today(),
        sector_class=sector_class,
        price=price,
        graham_fair_value=graham,
        owner_earnings=fcf0,
        owner_earnings_yield=oe_yield,
        wacc=wacc,
        terminal_growth=terminal_growth if wacc else None,
        dcf_bear=dcf_values["bear"],
        dcf_base=dcf_values["base"],
        dcf_bull=dcf_values["bull"],
        reverse_dcf_growth=reverse_growth,
        multiples=multiples,
        consolidated_fair_value=consolidated,
        margin_of_safety_pct=ms_pct,
        margin_of_safety_band=ms_band,
        confidence=confidence,
        inputs=inputs,
    )
    result.inputs["notes"] = explain(result)
    return result


def explain(r: FairValueResult) -> list[str]:
    """Notas de explicabilidade — por que um método não foi calculado, quais
    fontes foram usadas. Nunca omitir limitação (docs/00-visao-geral.md)."""
    notes: list[str] = []
    if r.sector_class == "financial":
        notes.append(
            "Empresa do setor financeiro: Graham, Owner Earnings e DCF não se aplicam bem a "
            "balanços de bancos/seguradoras. Valor justo consolidado usa só P/VP setorial."
        )
    else:
        if r.graham_fair_value is None:
            notes.append(
                "Graham Number não calculado: exige LPA e VPA positivos (empresa lucrativa)."
            )
        if r.dcf_base is None:
            notes.append(
                "DCF não calculado: faltou Fluxo de Caixa Livre (Yahoo Finance) ou WACC "
                "(Selic/beta indisponíveis) ou ações em circulação."
            )
    if not r.multiples:
        notes.append(
            "Múltiplos setoriais não calculados: amostra do setor com < 3 empresas comparáveis."
        )
    if r.inputs.get("eps_bvps_from_yahoo"):
        notes.append(
            "LPA/VPA vieram do Yahoo Finance (trailingEps/bookValue, não-oficial): o cálculo "
            "próprio (CVM) ainda não deriva esses dois campos por ação."
        )
    if r.owner_earnings is None:
        notes.append(
            "Fluxo de Caixa Livre indisponível no Yahoo Finance para este ativo — "
            "ver docs/known-issues.md (cobertura do Yahoo para tickers BR)."
        )
    notes.append(
        "WACC simplificado: CAPM (Selic + beta × prêmio de risco de 5,5% a.a.) + custo de "
        "dívida aproximado (Selic + spread de 3 p.p.), sem ajuste por estrutura-alvo de capital."
    )
    notes.append(
        "Owner Earnings é uma aproximação via FCF reportado pelo Yahoo Finance (fonte "
        "não-oficial) — não distingue capex de manutenção e de expansão."
    )
    return notes


def compute_and_persist(db: Session, asset: Asset) -> CompanyValuation | None:
    r = compute_fair_value(db, asset)
    if r is None:
        return None
    row = db.scalar(
        select(CompanyValuation).where(
            CompanyValuation.asset_id == asset.id, CompanyValuation.as_of == r.as_of
        )
    )
    if row is None:
        row = CompanyValuation(asset_id=asset.id, as_of=r.as_of)
        db.add(row)
    row.computed_at = utcnow()
    row.methodology_version = METHODOLOGY_VERSION
    row.sector_class = r.sector_class
    row.price_at_calc = r.price
    row.graham_fair_value = r.graham_fair_value
    row.owner_earnings = r.owner_earnings
    row.owner_earnings_yield = r.owner_earnings_yield
    row.wacc = r.wacc
    row.terminal_growth = r.terminal_growth
    row.dcf_fair_value_bear = r.dcf_bear
    row.dcf_fair_value_base = r.dcf_base
    row.dcf_fair_value_bull = r.dcf_bull
    row.reverse_dcf_implied_growth = r.reverse_dcf_growth
    row.multiples_fair_value_pl = r.multiples.get("pl")
    row.multiples_fair_value_pvp = r.multiples.get("pvp")
    row.multiples_fair_value_ev_ebitda = r.multiples.get("ev_ebitda")
    row.consolidated_fair_value = r.consolidated_fair_value
    row.margin_of_safety_pct = r.margin_of_safety_pct
    row.margin_of_safety_band = r.margin_of_safety_band
    row.confidence = r.confidence
    row.inputs_json = r.inputs
    return row


def load_valuations(db: Session, asset_ids: list[int]) -> dict[int, CompanyValuation]:
    """Snapshot mais recente por ativo (entre os ids pedidos)."""
    if not asset_ids:
        return {}
    rows = db.scalars(
        select(CompanyValuation)
        .where(CompanyValuation.asset_id.in_(asset_ids))
        .order_by(CompanyValuation.asset_id, CompanyValuation.as_of.desc())
    ).all()
    out: dict[int, CompanyValuation] = {}
    for row in rows:
        out.setdefault(row.asset_id, row)  # primeira ocorrência = mais recente (ordenado desc)
    return out
