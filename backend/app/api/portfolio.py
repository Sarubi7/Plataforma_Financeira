"""Endpoints de carteira (MVP single-user)."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.engines.portfolio import compute_composition, compute_performance, compute_summary
from app.engines.portfolio_optimizer import METHODOLOGY as OPTIMIZE_METHODOLOGY
from app.engines.portfolio_optimizer import apply_optimization, optimize_portfolio
from app.engines.risk import compute_risk
from app.models import Portfolio
from app.schemas.portfolio import (
    CompositionOut,
    OptimizedHoldingOut,
    PerformanceOut,
    PortfolioCompareOut,
    PortfolioCreate,
    PortfolioListItem,
    PortfolioOptimizeOut,
    PortfolioPatch,
    PortfolioSummaryOut,
    PositionInput,
    PositionOut,
    PositionsBulkInput,
    PositionsBulkOut,
)
from app.schemas.risk import RiskOut
from app.services import portfolio as svc
from app.services.portfolio_compare import compare_portfolios

router = APIRouter(prefix="/portfolios", tags=["portfolio"])


def _load(db: Session, portfolio_id: int) -> Portfolio:
    p = svc.get_portfolio(db, portfolio_id)
    if p is None:
        raise HTTPException(404, "Carteira não encontrada.")
    return p


def _summary_out(db: Session, p: Portfolio) -> PortfolioSummaryOut:
    s = compute_summary(db, p)
    return PortfolioSummaryOut(
        id=p.id,
        name=p.name,
        is_default=p.is_default,
        is_model_benchmark=p.is_model_benchmark,
        is_external_reference=p.is_external_reference,
        total_value=s.total_value,
        total_cost=s.total_cost,
        result_abs=s.result_abs,
        result_pct=s.result_pct,
        n_assets=s.n_assets,
        n_priced=s.n_priced,
        as_of=s.as_of,
        positions=[PositionOut(**asdict(pos)) for pos in s.positions],
    )


@router.get("/default", response_model=PortfolioSummaryOut)
def default_portfolio(db: Session = Depends(get_db)) -> PortfolioSummaryOut:
    """Carteira padrão (para o bloco 'Minha Carteira' do Dashboard)."""
    portfolios = svc.list_portfolios(db)
    if not portfolios:
        raise HTTPException(404, "Nenhuma carteira criada ainda.")
    default = next((p for p in portfolios if p.is_default), portfolios[0])
    return _summary_out(db, svc.get_portfolio(db, default.id))


@router.get("/compare", response_model=PortfolioCompareOut)
def compare(
    ids: str = Query(..., description="ids separados por vírgula (2 a 6)"),
    window: int = Query(252, description="janela de risco em pregões: 63, 126, 252 ou 504"),
    db: Session = Depends(get_db),
) -> PortfolioCompareOut:
    """Compara resultado e risco de 2 a 6 carteiras na mesma janela (ver
    ``services/portfolio_compare.py``). Declarada antes de ``/{portfolio_id}``."""
    try:
        wanted = list(dict.fromkeys(int(x) for x in ids.split(",") if x.strip()))
    except ValueError as exc:
        raise HTTPException(400, "ids deve ser inteiros separados por vírgula.") from exc
    if not 2 <= len(wanted) <= 6:
        raise HTTPException(400, "Escolha de 2 a 6 carteiras para comparar.")
    if window not in (63, 126, 252, 504):
        raise HTTPException(400, "window deve ser 63, 126, 252 ou 504.")
    portfolios = [_load(db, i) for i in wanted]
    return PortfolioCompareOut(**compare_portfolios(db, portfolios, window))


@router.get("", response_model=list[PortfolioListItem])
def list_portfolios(db: Session = Depends(get_db)) -> list[PortfolioListItem]:
    out = []
    for p in svc.list_portfolios(db):
        s = compute_summary(db, p)
        out.append(
            PortfolioListItem(
                id=p.id,
                name=p.name,
                is_default=p.is_default,
                is_model_benchmark=p.is_model_benchmark,
                is_external_reference=p.is_external_reference,
                n_assets=s.n_assets,
                total_value=s.total_value,
                result_pct=s.result_pct,
            )
        )
    return out


@router.post("", response_model=PortfolioSummaryOut, status_code=201)
def create_portfolio(body: PortfolioCreate, db: Session = Depends(get_db)) -> PortfolioSummaryOut:
    p = svc.create_portfolio(db, body.name)
    return _summary_out(db, _load(db, p.id))


@router.get("/{portfolio_id}", response_model=PortfolioSummaryOut)
def get_portfolio(portfolio_id: int, db: Session = Depends(get_db)) -> PortfolioSummaryOut:
    return _summary_out(db, _load(db, portfolio_id))


@router.patch("/{portfolio_id}", response_model=PortfolioSummaryOut)
def patch_portfolio(
    portfolio_id: int, body: PortfolioPatch, db: Session = Depends(get_db)
) -> PortfolioSummaryOut:
    p = _load(db, portfolio_id)
    if body.name:
        p.name = body.name.strip()
        db.commit()
    return _summary_out(db, _load(db, portfolio_id))


@router.delete("/{portfolio_id}", status_code=204)
def delete_portfolio(portfolio_id: int, db: Session = Depends(get_db)) -> None:
    p = _load(db, portfolio_id)
    db.delete(p)
    db.commit()


@router.put("/{portfolio_id}/positions", response_model=PortfolioSummaryOut)
def upsert_position(
    portfolio_id: int, body: PositionInput, db: Session = Depends(get_db)
) -> PortfolioSummaryOut:
    p = _load(db, portfolio_id)
    try:
        svc.upsert_position(db, p, body.ticker, body.quantity, body.avg_price, body.note)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return _summary_out(db, _load(db, portfolio_id))


@router.put("/{portfolio_id}/positions/bulk", response_model=PositionsBulkOut)
def bulk_update_positions(
    portfolio_id: int, body: PositionsBulkInput, db: Session = Depends(get_db)
) -> PositionsBulkOut:
    """Atualiza preço médio (e opcionalmente quantidade) de várias posições já
    existentes na carteira de uma vez — não cria posição nova (ver
    ``services.portfolio.bulk_update_positions``)."""
    p = _load(db, portfolio_id)
    updated, not_found = svc.bulk_update_positions(
        db, p, [(it.ticker, it.quantity, it.avg_price) for it in body.items]
    )
    return PositionsBulkOut(
        updated=updated, not_found=not_found, portfolio=_summary_out(db, _load(db, portfolio_id))
    )


@router.delete("/{portfolio_id}/positions/{ticker}", response_model=PortfolioSummaryOut)
def delete_position(
    portfolio_id: int, ticker: str, db: Session = Depends(get_db)
) -> PortfolioSummaryOut:
    p = _load(db, portfolio_id)
    if not svc.remove_position(db, p, ticker):
        raise HTTPException(404, f"{ticker!r} não está na carteira.")
    return _summary_out(db, _load(db, portfolio_id))


@router.get("/{portfolio_id}/performance", response_model=PerformanceOut)
def performance(
    portfolio_id: int, period: str = "1Y", db: Session = Depends(get_db)
) -> PerformanceOut:
    p = _load(db, portfolio_id)
    return PerformanceOut(**compute_performance(db, p, period))


@router.get("/{portfolio_id}/composition", response_model=CompositionOut)
def composition(portfolio_id: int, db: Session = Depends(get_db)) -> CompositionOut:
    p = _load(db, portfolio_id)
    return CompositionOut(**compute_composition(compute_summary(db, p)))


@router.get("/{portfolio_id}/risk", response_model=RiskOut)
def risk(portfolio_id: int, window: int = 252, db: Session = Depends(get_db)) -> RiskOut:
    p = _load(db, portfolio_id)
    r = compute_risk(db, p, window_days=max(63, min(window, 1260)))
    return RiskOut(
        window_days=r.window_days,
        as_of=r.as_of,
        n_assets=r.n_assets,
        n_analyzed=r.n_analyzed,
        data_sufficient=r.data_sufficient,
        methodology_version=r.methodology_version,
        note=r.note,
        volatility_annual_pct=r.volatility_annual_pct,
        return_annual_pct=r.return_annual_pct,
        risk_free_annual_pct=r.risk_free_annual_pct,
        risk_free_label=r.risk_free_label,
        sharpe=r.sharpe,
        beta=r.beta,
        max_drawdown_pct=r.max_drawdown_pct,
        drawdown_peak=r.drawdown_peak,
        drawdown_trough=r.drawdown_trough,
        drawdown_recovered=r.drawdown_recovered,
        underwater=r.underwater,
        concentration=r.concentration or None,
        correlation=r.correlation or None,
        diversification=r.diversification or None,
        risk_score=r.risk_score or None,
        contributions=r.contributions,
        alerts=[asdict(a) for a in r.alerts],
    )


def _optimize_out(result) -> PortfolioOptimizeOut:
    return PortfolioOptimizeOut(
        data_ok=result.data_ok,
        note=result.note,
        n_assets=result.n_assets,
        n_included=result.n_included,
        lookback_days=result.lookback_days,
        as_of=result.as_of,
        capital_considered=result.capital_considered,
        weight_cap_pct=result.weight_cap_pct,
        risk_free_annual_pct=result.risk_free_annual_pct,
        current_return_pct=result.current_return_pct,
        current_volatility_pct=result.current_volatility_pct,
        current_sharpe=result.current_sharpe,
        optimized_return_pct=result.optimized_return_pct,
        optimized_volatility_pct=result.optimized_volatility_pct,
        optimized_sharpe=result.optimized_sharpe,
        avg_correlation=result.avg_correlation,
        holdings=[OptimizedHoldingOut(**asdict(h)) for h in result.holdings],
        methodology=OPTIMIZE_METHODOLOGY,
    )


@router.get("/{portfolio_id}/optimize", response_model=PortfolioOptimizeOut)
def preview_optimize(
    portfolio_id: int, lookback: int = 504, db: Session = Depends(get_db)
) -> PortfolioOptimizeOut:
    """Pré-visualiza os pesos que maximizam o Índice de Sharpe esperado da carteira,
    sem alterar nada — ver ``engines/portfolio_optimizer.py``."""
    p = _load(db, portfolio_id)
    return _optimize_out(optimize_portfolio(db, p, lookback))


@router.post("/{portfolio_id}/optimize/apply", response_model=PortfolioSummaryOut)
def apply_optimize(
    portfolio_id: int, lookback: int = 504, db: Session = Depends(get_db)
) -> PortfolioSummaryOut:
    """Recalcula (mesma lógica do preview, para evitar dados obsoletos) e aplica os
    pesos ótimos às quantidades da carteira."""
    p = _load(db, portfolio_id)
    result = optimize_portfolio(db, p, lookback)
    if not result.data_ok:
        raise HTTPException(400, result.note or "Não foi possível otimizar esta carteira.")
    apply_optimization(db, p, result)
    return _summary_out(db, _load(db, portfolio_id))
