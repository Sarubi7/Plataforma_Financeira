"""Monta a Matriz de Oportunidades: para cada ativo do universo, cruza valor
justo (CompanyValuation, §18), consenso de analistas (AnalystConsensus, §19),
presença nas carteiras monitoradas (Portfolio/PortfolioPosition) e Fundamental
Score (CompanyFundamentals, §14). Nenhum cálculo novo — só junta o que os
outros serviços já calculam. Ver app/engines/opportunities.py.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.engines.opportunities import OpportunityRow, PortfolioHolding, build_row
from app.engines.portfolio import compute_summary
from app.models import Asset
from app.services import portfolio as portfolio_svc
from app.services.assets import asset_sector
from app.services.consensus import load_consensus
from app.services.fundamentals import load_fundamentals
from app.services.valuation import load_valuations

_UNIVERSE_TYPES = ("STOCK", "UNIT")


def _portfolio_kind(p) -> str:  # noqa: ANN001 — Portfolio, import tardio evitaria ciclo
    if p.is_model_benchmark:
        return "modelo"
    if p.is_external_reference:
        return "consultor"
    return "minha_carteira"


def _holdings_by_ticker(db: Session) -> dict[str, list[PortfolioHolding]]:
    portfolios = portfolio_svc.list_portfolios(db)
    out: dict[str, list[PortfolioHolding]] = {}
    for p in portfolios:
        if not p.positions:
            continue
        summary = compute_summary(db, p)
        kind = _portfolio_kind(p)
        for pos in summary.positions:
            if not pos.weight:
                continue
            out.setdefault(pos.ticker, []).append(
                PortfolioHolding(
                    portfolio_id=p.id,
                    portfolio_name=p.name,
                    kind=kind,
                    weight_pct=round(pos.weight, 2),
                )
            )
    return out


def build_opportunity_matrix(db: Session) -> list[OpportunityRow]:
    assets = list(
        db.scalars(
            select(Asset)
            .options(selectinload(Asset.company))
            .where(Asset.is_active.is_(True), Asset.type.in_(_UNIVERSE_TYPES))
        )
    )
    ids = [a.id for a in assets]
    valuations = load_valuations(db, ids)
    consensus = load_consensus(db, ids)
    fundamentals = load_fundamentals(db, ids)
    holdings_by_ticker = _holdings_by_ticker(db)

    rows: list[OpportunityRow] = []
    for a in assets:
        val = valuations.get(a.id)
        cons = consensus.get(a.id)
        fund = fundamentals.get(a.id)
        if val is None and cons is None and fund is None:
            continue
        price = (val.price_at_calc if val else None) or (cons.price_at_calc if cons else None)
        rows.append(
            build_row(
                ticker=a.ticker,
                name=a.name,
                sector=asset_sector(a),
                price=price,
                margin_of_safety_pct=val.margin_of_safety_pct if val else None,
                margin_of_safety_band=val.margin_of_safety_band if val else None,
                discount_vs_median_pct=cons.discount_vs_median_pct if cons else None,
                discount_band=cons.discount_band if cons else None,
                recommendation_label=cons.recommendation_label if cons else None,
                n_analysts=cons.n_analysts if cons else None,
                reliability=cons.reliability if cons else None,
                fundamental_score=fund.fundamental_score if fund else None,
                holdings=holdings_by_ticker.get(a.ticker, []),
            )
        )
    return rows
