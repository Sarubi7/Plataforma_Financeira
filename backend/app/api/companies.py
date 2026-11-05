"""Endpoints por empresa: overview, fundamentos, valuation, score."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import METHODOLOGY_VERSION
from app.database import get_db
from app.engines.scoring import score_band
from app.models import Asset, AssetPriceLatest, CompanyFundamentals, FundamentalPeriod
from app.schemas.assets import (
    CompanyOverviewOut,
    FinancialHistoryOut,
    FinancialPeriodOut,
    FundamentalsOut,
    MetricGroupOut,
    MetricValueOut,
    ScoreComponentOut,
    ScoreOut,
    SnapshotBandOut,
    ValuationOut,
)
from app.schemas.envelope import SourceRef
from app.services.assets import asset_sector
from app.services.data_sources import source_ref
from app.services.fundamentals import METRIC_META, load_fundamentals, metric, snapshot_bands

router = APIRouter(prefix="/companies", tags=["companies"])

_GROUPS: list[tuple[str, list[str]]] = [
    ("Rentabilidade", ["roe", "roic", "roa", "gross_margin", "ebit_margin", "net_margin"]),
    ("Crescimento", ["revenue_cagr_5y", "revenue_growth_yoy", "net_income_growth_yoy"]),
    (
        "Endividamento e liquidez",
        ["net_debt", "gross_debt", "net_debt_equity", "net_debt_ebitda",
         "interest_coverage", "current_ratio"],
    ),
    ("Resultados (12 meses)", ["revenue_ttm", "ebit_ttm", "net_income_ttm"]),
    ("Balanço", ["total_assets", "equity", "cash", "shares_outstanding"]),
]

_VALUATION_KEYS = ["pl", "pvp", "psr", "p_ebit", "ev_ebit", "ev_ebitda", "dividend_yield"]


def _resolve(db: Session, ticker: str) -> Asset:
    asset = db.scalar(
        select(Asset).options(selectinload(Asset.company)).where(Asset.ticker == ticker.upper())
    )
    if asset is None:
        raise HTTPException(404, f"Ativo {ticker!r} não encontrado.")
    return asset


def _fund_source(f: CompanyFundamentals) -> SourceRef:
    return source_ref(f.source_key)


@router.get("/{ticker}/overview", response_model=CompanyOverviewOut)
def company_overview(ticker: str, db: Session = Depends(get_db)) -> CompanyOverviewOut:
    asset = _resolve(db, ticker)
    latest = db.get(AssetPriceLatest, asset.id)
    f = load_fundamentals(db, [asset.id]).get(asset.id)

    key_metrics = []
    if f:
        for k in ["roe", "roic", "ebitda_margin", "net_margin", "net_debt_ebitda", "pl",
                  "pvp", "dividend_yield"]:
            v = getattr(f, k, None)
            if v is not None:
                key_metrics.append(MetricValueOut(**metric(k, v)))

    return CompanyOverviewOut(
        ticker=asset.ticker,
        name=asset.name,
        sector=asset_sector(asset),
        subsector=asset.company.subsector if asset.company else None,
        price=latest.price if latest else None,
        change_pct=latest.change_pct if latest else None,
        market_cap=(latest.market_cap if latest else None) or (f.market_cap if f else None),
        week52_high=latest.week52_high if latest else None,
        week52_low=latest.week52_low if latest else None,
        price_source=source_ref(latest.source_key) if latest and latest.source_key else None,
        price_as_of=latest.ref_date if latest else None,
        key_metrics=key_metrics,
        snapshot=[SnapshotBandOut(**b) for b in (snapshot_bands(f) if f else [])],
        fundamentals_source=_fund_source(f) if f else None,
        fundamentals_as_of=f.ref_date if f else None,
    )


@router.get("/{ticker}/fundamentals", response_model=FundamentalsOut)
def company_fundamentals(ticker: str, db: Session = Depends(get_db)) -> FundamentalsOut:
    asset = _resolve(db, ticker)
    f = load_fundamentals(db, [asset.id]).get(asset.id)
    if f is None:
        raise HTTPException(404, "Sem fundamentos para este ativo ainda.")

    groups = []
    for title, keys in _GROUPS:
        metrics = [
            MetricValueOut(**metric(k, getattr(f, k, None)))
            for k in keys
            if k in METRIC_META
        ]
        if any(m.value is not None for m in metrics):
            groups.append(MetricGroupOut(title=title, metrics=metrics))

    is_internal = f.source_key == "internal_calc"
    if is_internal:
        note = (
            "Rentabilidade, crescimento e endividamento são cálculo próprio a partir das "
            "demonstrações da CVM. Múltiplos de mercado (P/L, P/VP, Dividend Yield etc., "
            "quando exibidos) vêm do Fundamentus — dependem de preço e proventos, fora do "
            "escopo desse cálculo."
        )
    elif f.source_key == "yahoo_finance":
        note = (
            "BDR/ETF: sem cobertura da CVM nem do Fundamentus. Dividend Yield vem do "
            "Yahoo Finance (fonte não-oficial) — demais indicadores e Fundamental Score "
            "não se aplicam a este tipo de ativo."
        )
    else:
        note = (
            "Indicadores calculados pela fonte (Fundamentus). O cálculo próprio "
            "a partir das demonstrações da CVM chega para a Camada 1."
        )
    return FundamentalsOut(
        ticker=asset.ticker,
        name=asset.name,
        sector=asset_sector(asset),
        source=_fund_source(f),
        as_of=f.ref_date,
        fetched_at=f.fetched_at,
        confidence=f.confidence,
        methodology_version=f.methodology_version,
        is_internal=is_internal,
        note=note,
        groups=groups,
    )


@router.get("/{ticker}/valuation", response_model=ValuationOut)
def company_valuation(ticker: str, db: Session = Depends(get_db)) -> ValuationOut:
    asset = _resolve(db, ticker)
    f = load_fundamentals(db, [asset.id]).get(asset.id)
    if f is None:
        raise HTTPException(404, "Sem dados de valuation para este ativo ainda.")
    multiples = [
        MetricValueOut(**metric(k, getattr(f, k, None)))
        for k in _VALUATION_KEYS
        if getattr(f, k, None) is not None
    ]
    return ValuationOut(
        ticker=asset.ticker,
        source=_fund_source(f),
        as_of=f.ref_date,
        fetched_at=f.fetched_at,
        multiples=multiples,
        note="Série histórica de múltiplos e comparação com a média própria chegam com o "
        "parser da CVM (Fase 2.4).",
    )


@router.get("/{ticker}/history", response_model=FinancialHistoryOut)
def company_history(ticker: str, db: Session = Depends(get_db)) -> FinancialHistoryOut:
    asset = _resolve(db, ticker)
    if asset.company_id is None:
        raise HTTPException(404, "Empresa sem histórico financeiro (CVM) ainda.")
    periods = list(
        db.scalars(
            select(FundamentalPeriod)
            .where(
                FundamentalPeriod.company_id == asset.company_id,
                FundamentalPeriod.period_type == "ANNUAL",
            )
            .order_by(FundamentalPeriod.fiscal_year)
        )
    )
    if not periods:
        raise HTTPException(404, "Histórico financeiro da CVM ainda não processado.")
    return FinancialHistoryOut(
        ticker=asset.ticker,
        name=asset.name,
        source=source_ref("cvm"),
        methodology_version=periods[-1].methodology_version,
        periods=[
            FinancialPeriodOut(
                fiscal_year=p.fiscal_year,
                fiscal_period=p.fiscal_period,
                period_end=p.period_end,
                is_consolidated=p.is_consolidated,
                revenue=p.revenue,
                gross_profit=p.gross_profit,
                ebit=p.ebit,
                ebitda=p.ebitda,
                net_income=p.net_income,
                equity=p.equity,
                gross_debt=p.gross_debt,
                net_debt=p.net_debt,
                total_assets=p.total_assets,
            )
            for p in periods
        ],
        note="Demonstrações consolidadas anuais (DFP) da CVM. Valores em reais.",
    )


@router.get("/{ticker}/score", response_model=ScoreOut)
def company_score(ticker: str, db: Session = Depends(get_db)) -> ScoreOut:
    asset = _resolve(db, ticker)
    f = load_fundamentals(db, [asset.id]).get(asset.id)
    if f is None or f.score_components is None:
        raise HTTPException(404, "Fundamental Score ainda não calculado para este ativo.")
    comps = [
        ScoreComponentOut(
            pillar=c["pillar"],
            weight=c["weight"],
            raw=c.get("raw"),
            normalized=c.get("normalized"),
            inputs=c.get("inputs", {}),
        )
        for c in f.score_components.get("components", [])
    ]
    return ScoreOut(
        ticker=asset.ticker,
        score=f.fundamental_score,
        band=score_band(f.fundamental_score),
        methodology_version=f.score_components.get("methodology_version", METHODOLOGY_VERSION),
        components=comps,
        note="Percentis calculados sobre o universo com dado disponível. Consistência "
        "usa a margem líquida como proxy até haver histórico da CVM.",
    )
