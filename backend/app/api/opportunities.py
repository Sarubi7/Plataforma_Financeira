"""Matriz de Oportunidades — Módulos 5-6 do briefing "Consenso de Mercado &
Preço Justo": cruza valor justo, consenso de analistas, presença em carteiras
monitoradas e Fundamental Score. Ver docs/01-metodologia.md §20.
"""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.opportunities import OpportunityMatrixOut, OpportunityRowOut, PortfolioHoldingOut
from app.services.opportunities import build_opportunity_matrix

router = APIRouter(prefix="/opportunities", tags=["opportunities"])

_SORT_GETTERS = {
    "discount": lambda r: max(
        (v for v in (r.margin_of_safety_pct, r.discount_vs_median_pct) if v is not None),
        default=None,
    ),
    "margin_of_safety_pct": lambda r: r.margin_of_safety_pct,
    "discount_vs_median_pct": lambda r: r.discount_vs_median_pct,
    "fundamental_score": lambda r: r.fundamental_score,
    "n_portfolios": lambda r: r.n_portfolios,
    "n_analysts": lambda r: r.n_analysts,
    "price": lambda r: r.price,
}


def _sort_rows(rows: list, sort: str, order: str) -> list:
    """Ordena; linhas sem o campo pedido sempre ficam no fim, independente da
    direção — não faz sentido "maior/menor que ausente"."""
    getter = _SORT_GETTERS[sort]
    with_value = [r for r in rows if getter(r) is not None]
    without_value = [r for r in rows if getter(r) is None]
    with_value.sort(key=getter, reverse=(order == "desc"))
    return with_value + without_value


@router.get("/matrix", response_model=OpportunityMatrixOut)
def opportunity_matrix(
    db: Session = Depends(get_db),
    limit: int = Query(50, ge=1, le=300),
    sector: str | None = None,
    classification: str | None = Query(
        None, pattern="^(Oportunidade|Monitorar|Avaliar preço|Sem sinal)$"
    ),
    min_portfolios: int = Query(0, ge=0),
    only_own: bool = False,
    search: str | None = None,
    sort: str = Query("discount", pattern=f"^({'|'.join(_SORT_GETTERS)})$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
) -> OpportunityMatrixOut:
    rows = build_opportunity_matrix(db)

    if sector:
        rows = [r for r in rows if r.sector == sector]
    if classification:
        rows = [r for r in rows if r.classification == classification]
    if min_portfolios:
        rows = [r for r in rows if r.n_portfolios >= min_portfolios]
    if only_own:
        rows = [r for r in rows if r.held_by_own]
    if search:
        s = search.strip().lower()
        rows = [r for r in rows if s in r.ticker.lower() or s in (r.name or "").lower()]

    rows = _sort_rows(rows, sort, order)

    items = [
        OpportunityRowOut(
            ticker=r.ticker,
            name=r.name,
            sector=r.sector,
            price=r.price,
            margin_of_safety_pct=r.margin_of_safety_pct,
            margin_of_safety_band=r.margin_of_safety_band,
            discount_vs_median_pct=r.discount_vs_median_pct,
            discount_band=r.discount_band,
            recommendation_label=r.recommendation_label,
            n_analysts=r.n_analysts,
            reliability=r.reliability,
            fundamental_score=r.fundamental_score,
            holdings=[PortfolioHoldingOut(**asdict(h)) for h in r.holdings],
            n_portfolios=r.n_portfolios,
            held_by_own=r.held_by_own,
            held_by_model=r.held_by_model,
            n_consultant_holdings=r.n_consultant_holdings,
            classification=r.classification,
            classification_reasons=r.classification_reasons,
        )
        for r in rows[:limit]
    ]
    return OpportunityMatrixOut(
        total=len(rows),
        items=items,
        note=(
            "Cruza valor justo (§18), consenso de analistas (§19), carteiras monitoradas e "
            "Fundamental Score (§14) — nenhum é recálculo, só combinação. Classificação é regra "
            "de corte transparente (ver docs/01-metodologia.md §20), não é recomendação de "
            "investimento."
        ),
    )
