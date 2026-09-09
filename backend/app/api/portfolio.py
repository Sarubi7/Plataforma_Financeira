"""Endpoints de carteira (MVP single-user)."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.engines.portfolio import compute_composition, compute_performance, compute_summary
from app.models import Portfolio
from app.schemas.portfolio import (
    CompositionOut,
    PerformanceOut,
    PortfolioCreate,
    PortfolioListItem,
    PortfolioPatch,
    PortfolioSummaryOut,
    PositionInput,
    PositionOut,
)
from app.services import portfolio as svc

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


@router.get("", response_model=list[PortfolioListItem])
def list_portfolios(db: Session = Depends(get_db)) -> list[PortfolioListItem]:
    out = []
    for p in svc.list_portfolios(db):
        s = compute_summary(db, p)
        out.append(
            PortfolioListItem(
                id=p.id, name=p.name, is_default=p.is_default,
                n_assets=s.n_assets, total_value=s.total_value, result_pct=s.result_pct,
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
