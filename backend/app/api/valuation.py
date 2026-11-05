"""Valor justo por ativo — Graham, Owner Earnings, DCF (3 cenários), Reverse
DCF, múltiplos setoriais e margem de segurança. Ver docs/01-metodologia.md §18.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.engines.valuation import margin_of_safety
from app.models import Asset, CompanyValuation
from app.schemas.valuation import (
    DcfAssumptionsIn,
    DcfOut,
    DcfScenariosOut,
    FairValueOut,
    MultiplesFairValueOut,
    ValuationRankingItemOut,
    ValuationRankingOut,
)
from app.services.assets import asset_sector
from app.services.data_sources import source_ref
from app.services.fundamentals import load_fundamentals
from app.services.valuation import (
    DEFAULT_GROWTH_SCENARIOS,
    DEFAULT_PROJECTION_YEARS,
    DEFAULT_TERMINAL_GROWTH,
    compute_and_persist,
    compute_fair_value,
    load_valuations,
)

router = APIRouter(tags=["valuation"])


def _resolve(db: Session, ticker: str) -> Asset:
    asset = db.scalar(
        select(Asset).options(selectinload(Asset.company)).where(Asset.ticker == ticker.upper())
    )
    if asset is None:
        raise HTTPException(404, f"Ativo {ticker!r} não encontrado.")
    return asset


def _row_to_out(ticker: str, row: CompanyValuation) -> FairValueOut:
    notes = (row.inputs_json or {}).get("notes", [])
    return FairValueOut(
        ticker=ticker,
        as_of=row.as_of,
        sector_class=row.sector_class,
        price=row.price_at_calc,
        graham_fair_value=row.graham_fair_value,
        owner_earnings=row.owner_earnings,
        owner_earnings_yield=row.owner_earnings_yield,
        wacc=row.wacc,
        terminal_growth=row.terminal_growth,
        dcf=DcfScenariosOut(
            bear=row.dcf_fair_value_bear, base=row.dcf_fair_value_base, bull=row.dcf_fair_value_bull
        ),
        reverse_dcf_implied_growth=row.reverse_dcf_implied_growth,
        multiples=MultiplesFairValueOut(
            pl=row.multiples_fair_value_pl,
            pvp=row.multiples_fair_value_pvp,
            ev_ebitda=row.multiples_fair_value_ev_ebitda,
        ),
        consolidated_fair_value=row.consolidated_fair_value,
        margin_of_safety_pct=row.margin_of_safety_pct,
        margin_of_safety_band=row.margin_of_safety_band,
        confidence=row.confidence,
        methodology_version=row.methodology_version,
        source=source_ref("internal_calc"),
        notes=notes,
        inputs=row.inputs_json or {},
    )


@router.get("/companies/{ticker}/fair-value", response_model=FairValueOut)
def company_fair_value(ticker: str, db: Session = Depends(get_db)) -> FairValueOut:
    asset = _resolve(db, ticker)
    row = load_valuations(db, [asset.id]).get(asset.id)
    if row is None or row.as_of < date.today():
        fresh = compute_and_persist(db, asset)
        if fresh is not None:
            db.commit()
            row = fresh
    if row is None:
        raise HTTPException(
            404, "Sem dados suficientes para calcular o valor justo deste ativo ainda."
        )
    return _row_to_out(asset.ticker, row)


@router.post("/companies/{ticker}/fair-value/dcf", response_model=DcfOut)
def company_fair_value_dcf(
    ticker: str, body: DcfAssumptionsIn, db: Session = Depends(get_db)
) -> DcfOut:
    """DCF sob demanda com premissas editadas pelo usuário — não persiste.
    Permite ver o impacto de outras taxas de crescimento/WACC instantaneamente."""
    asset = _resolve(db, ticker)
    scenarios = dict(DEFAULT_GROWTH_SCENARIOS)
    if body.growth_bear is not None:
        scenarios["bear"] = body.growth_bear
    if body.growth_base is not None:
        scenarios["base"] = body.growth_base
    if body.growth_bull is not None:
        scenarios["bull"] = body.growth_bull
    terminal_growth = (
        body.terminal_growth if body.terminal_growth is not None else DEFAULT_TERMINAL_GROWTH
    )
    years = body.projection_years or DEFAULT_PROJECTION_YEARS

    r = compute_fair_value(
        db,
        asset,
        growth_scenarios=scenarios,
        terminal_growth=terminal_growth,
        projection_years=years,
    )
    if r is None:
        raise HTTPException(404, "Sem dados suficientes para o DCF deste ativo.")
    ms_pct, ms_band = margin_of_safety(r.dcf_base, r.price)
    return DcfOut(
        ticker=asset.ticker,
        price=r.price,
        wacc=r.wacc,
        terminal_growth=r.terminal_growth,
        projection_years=years,
        growth_scenarios=scenarios,
        dcf=DcfScenariosOut(bear=r.dcf_bear, base=r.dcf_base, bull=r.dcf_bull),
        margin_of_safety_base_pct=ms_pct,
        margin_of_safety_base_band=ms_band,
        note="Cálculo sob demanda com as premissas enviadas; não é salvo no histórico.",
    )


@router.get("/valuation/ranking", response_model=ValuationRankingOut)
def valuation_ranking(
    db: Session = Depends(get_db),
    limit: int = Query(20, ge=1, le=200),
    min_market_cap: float = Query(
        0.0, ge=0, description="Filtra micro-caps/ilíquidas (ex.: 500000000 = R$ 500 mi)."
    ),
    min_fundamental_score: float | None = Query(
        None,
        ge=0,
        le=100,
        description="Exige Fundamental Score mínimo (qualidade) — ver docs/01-metodologia.md §14.",
    ),
) -> ValuationRankingOut:
    """Maiores descontos sobre o valor justo — docs/00-visao-geral.md §7.

    Desconto alto por si só NÃO é sinal de oportunidade: empresas pequenas,
    ilíquidas ou em dificuldade financeira também aparecem com margem de
    segurança alta (preço reflete o risco, não um erro de precificação). Por
    isso o item traz o Fundamental Score ao lado — combine os dois (qualidade
    + preço), e use os filtros para restringir a universo líquido/de qualidade.
    """
    assets = list(
        db.scalars(
            select(Asset)
            .options(selectinload(Asset.company))
            .where(Asset.is_active.is_(True), Asset.type.in_(("STOCK", "UNIT")))
        )
    )
    valuations = load_valuations(db, [a.id for a in assets])
    fundamentals = load_fundamentals(db, [a.id for a in assets])
    by_id = {a.id: a for a in assets}

    items = []
    for aid, row in valuations.items():
        if row.margin_of_safety_pct is None:
            continue
        f = fundamentals.get(aid)
        market_cap = f.market_cap if f else None
        score = f.fundamental_score if f else None
        if market_cap is not None and market_cap < min_market_cap:
            continue
        if min_fundamental_score is not None and (score is None or score < min_fundamental_score):
            continue
        items.append(
            ValuationRankingItemOut(
                ticker=by_id[aid].ticker,
                name=by_id[aid].name,
                sector=asset_sector(by_id[aid]),
                price=row.price_at_calc,
                market_cap=market_cap,
                consolidated_fair_value=row.consolidated_fair_value,
                margin_of_safety_pct=row.margin_of_safety_pct,
                margin_of_safety_band=row.margin_of_safety_band,
                confidence=row.confidence,
                fundamental_score=score,
                as_of=row.as_of,
            )
        )
    items.sort(key=lambda i: i.margin_of_safety_pct, reverse=True)
    return ValuationRankingOut(
        total=len(items),
        items=items[:limit],
        note=(
            "Ranking do snapshot mais recente de cada ativo (atualizado por "
            "'python -m scripts.manage refresh-valuation'). Pontuação de modelo, não "
            "recomendação de investimento — ver metodologia."
        ),
    )
