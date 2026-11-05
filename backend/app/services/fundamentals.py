"""Acesso e apresentação de fundamentos."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CompanyFundamentals
from app.models.fundamentals import FUNDAMENTAL_METRICS

# Preferência de fonte: cálculo próprio (CVM) > Fundamentus > Yahoo Finance (só
# preenche BDR/ETF, que os dois primeiros não cobrem — ver ingestion/yahoo_fundamentals.py).
SOURCE_PRIORITY = ["internal_calc", "fundamentus", "yahoo_finance"]

# key -> (rótulo, unidade). unidade: pct | ratio | x | currency | shares | price
METRIC_META: dict[str, tuple[str, str]] = {
    "price": ("Preço", "price"),
    "pl": ("P/L", "x"),
    "pvp": ("P/VP", "x"),
    "psr": ("PSR", "x"),
    "p_ebit": ("P/EBIT", "x"),
    "ev_ebit": ("EV/EBIT", "x"),
    "ev_ebitda": ("EV/EBITDA", "x"),
    "dividend_yield": ("Dividend Yield", "pct"),
    "gross_margin": ("Margem Bruta", "pct"),
    "ebit_margin": ("Margem EBIT", "pct"),
    "ebitda_margin": ("Margem EBITDA", "pct"),
    "net_margin": ("Margem Líquida", "pct"),
    "roe": ("ROE", "pct"),
    "roic": ("ROIC", "pct"),
    "roa": ("ROA", "pct"),
    "revenue_cagr_5y": ("Crescimento Receita (5a)", "pct"),
    "revenue_growth_yoy": ("Crescimento Receita (a/a)", "pct"),
    "net_income_growth_yoy": ("Crescimento Lucro (a/a)", "pct"),
    "net_debt_equity": ("Dívida Líquida / Patrimônio", "ratio"),
    "net_debt_ebitda": ("Dívida Líquida / EBITDA", "ratio"),
    "interest_coverage": ("Cobertura de Juros", "x"),
    "current_ratio": ("Liquidez Corrente", "ratio"),
    "lpa": ("LPA", "currency"),
    "vpa": ("VPA", "currency"),
    "market_cap": ("Valor de Mercado", "currency"),
    "enterprise_value": ("Valor da Firma (EV)", "currency"),
    "shares_outstanding": ("Ações em Circulação", "shares"),
    "revenue_ttm": ("Receita Líquida (12m)", "currency"),
    "ebit_ttm": ("EBIT (12m)", "currency"),
    "net_income_ttm": ("Lucro Líquido (12m)", "currency"),
    "total_assets": ("Ativo Total", "currency"),
    "equity": ("Patrimônio Líquido", "currency"),
    "gross_debt": ("Dívida Bruta", "currency"),
    "net_debt": ("Dívida Líquida", "currency"),
    "cash": ("Caixa e Equivalentes", "currency"),
    "margin_of_safety_pct": ("Margem de Segurança", "pct"),
    "consolidated_fair_value": ("Valor Justo Consolidado", "price"),
}


def _group_by_asset(
    db: Session, asset_ids: Iterable[int]
) -> dict[int, dict[str, CompanyFundamentals]]:
    ids = list(asset_ids)
    if not ids:
        return {}
    rows = db.scalars(
        select(CompanyFundamentals).where(CompanyFundamentals.asset_id.in_(ids))
    ).all()
    by_asset: dict[int, dict[str, CompanyFundamentals]] = {}
    for r in rows:
        by_asset.setdefault(r.asset_id, {})[r.source_key] = r
    return by_asset


def _primary_row(per_source: dict[str, CompanyFundamentals]) -> CompanyFundamentals:
    """Linha "dona" dos metadados (confiança, fundamental_score) — a de maior
    prioridade (SOURCE_PRIORITY), para quem for persistir algo derivado."""
    for key in SOURCE_PRIORITY:
        if key in per_source:
            return per_source[key]
    return next(iter(per_source.values()))


def _merge(per_source: dict[str, CompanyFundamentals]) -> CompanyFundamentals:
    """Linha de leitura: cada métrica vem da fonte de maior prioridade que a tiver.

    ``internal_calc`` (cálculo próprio via CVM) não deriva múltiplos de mercado como
    P/L ou Dividend Yield — dependem de preço e proventos, fora do escopo das
    demonstrações financeiras (ver app/engines/fundamental_data.py:compute_indicators).
    Sem esse fallback campo a campo, qualquer empresa com linha internal_calc perdia
    esses indicadores mesmo quando o Fundamentus os tinha. Retorna um objeto
    transitório (nunca adicionado à sessão) para não sobrescrever a linha original.
    """
    primary = _primary_row(per_source)
    if len(per_source) == 1:
        return primary
    ordered = [per_source[k] for k in SOURCE_PRIORITY if k in per_source]
    ordered += [r for k, r in per_source.items() if k not in SOURCE_PRIORITY]

    merged = CompanyFundamentals(asset_id=primary.asset_id, source_key=primary.source_key)
    merged.source_id = primary.source_id
    merged.ref_date = primary.ref_date
    merged.fetched_at = primary.fetched_at
    merged.confidence = primary.confidence
    merged.methodology_version = primary.methodology_version
    merged.fundamental_score = primary.fundamental_score
    merged.score_components = primary.score_components
    for m in FUNDAMENTAL_METRICS:
        value = None
        for row in ordered:
            value = getattr(row, m)
            if value is not None:
                break
        setattr(merged, m, value)
    return merged


def load_fundamentals(db: Session, asset_ids: Iterable[int]) -> dict[int, CompanyFundamentals]:
    """Fundamentos por ativo para leitura/exibição — mesclados campo a campo (ver _merge)."""
    return {aid: _merge(per_source) for aid, per_source in _group_by_asset(db, asset_ids).items()}


def load_primary_fundamentals(
    db: Session, asset_ids: Iterable[int]
) -> dict[int, CompanyFundamentals]:
    """Linha real (rastreada pela sessão, respeitando SOURCE_PRIORITY) por ativo —
    para persistir campos derivados (ex.: fundamental_score) na fonte certa."""
    return {aid: _primary_row(per_source) for aid, per_source in _group_by_asset(db, asset_ids).items()}


def metric(key: str, value: float | None) -> dict:
    label, unit = METRIC_META.get(key, (key, "ratio"))
    return {"key": key, "label": label, "value": value, "unit": unit}


# --------------------------------------------------------------------------- #
# Company Snapshot — classificações com regras transparentes
# --------------------------------------------------------------------------- #
def snapshot_bands(f: CompanyFundamentals) -> list[dict]:
    bands: list[dict] = []

    # Saúde financeira: endividamento + liquidez + rentabilidade
    nde = f.net_debt_ebitda
    roe = f.roe
    health_basis: list[str] = []
    score = 0
    n = 0
    if nde is not None:
        n += 1
        health_basis.append(f"Dívida Líquida/EBITDA = {nde:.2f} (forte < 1,5; fraco > 3)")
        score += 2 if nde < 1.5 else 1 if nde <= 3 else 0
    if roe is not None:
        n += 1
        health_basis.append(f"ROE = {roe * 100:.1f}% (forte > 15%; fraco < 5%)")
        score += 2 if roe > 0.15 else 1 if roe >= 0.05 else 0
    if f.current_ratio is not None:
        n += 1
        health_basis.append(f"Liquidez Corrente = {f.current_ratio:.2f} (forte > 1,5)")
        score += 2 if f.current_ratio > 1.5 else 1 if f.current_ratio >= 1 else 0
    if n:
        avg = score / n
        rating = "Forte" if avg >= 1.6 else "Moderada" if avg >= 0.8 else "Fraca"
        bands.append({"label": "Saúde financeira", "rating": rating, "basis": health_basis})

    # Crescimento: CAGR de receita 5a
    cagr = f.revenue_cagr_5y
    if cagr is not None:
        rating = "Alto" if cagr > 0.12 else "Moderado" if cagr >= 0.04 else "Baixo"
        basis = (
            f"Crescimento de receita em 5 anos = {cagr * 100:.1f}% a.a. (alto > 12%; baixo < 4%)"
        )
        bands.append({"label": "Crescimento", "rating": rating, "basis": [basis]})

    # Endividamento
    if nde is not None:
        rating = "Baixo" if nde < 1.5 else "Moderado" if nde <= 3 else "Elevado"
        basis = [f"Dívida Líquida/EBITDA = {nde:.2f} (baixo < 1,5; elevado > 3)"]
        if f.net_debt_equity is not None:
            basis.append(f"Dívida Líquida/Patrimônio = {f.net_debt_equity:.2f}")
        bands.append({"label": "Endividamento", "rating": rating, "basis": basis})

    return bands
