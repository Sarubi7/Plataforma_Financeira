"""Serviços de carteira: CRUD e snapshot."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.engines.portfolio import compute_summary
from app.models import Asset, Portfolio, PortfolioPosition, PortfolioSnapshot
from app.models.base import utcnow


def get_portfolio(db: Session, portfolio_id: int) -> Portfolio | None:
    return db.scalar(
        select(Portfolio)
        .options(selectinload(Portfolio.positions).selectinload(PortfolioPosition.asset))
        .where(Portfolio.id == portfolio_id)
    )


def list_portfolios(db: Session) -> list[Portfolio]:
    return list(
        db.scalars(
            select(Portfolio)
            .options(selectinload(Portfolio.positions))
            .order_by(Portfolio.is_default.desc(), Portfolio.id)
        )
    )


def create_portfolio(db: Session, name: str) -> Portfolio:
    is_first = db.scalar(select(Portfolio.id).limit(1)) is None
    p = Portfolio(name=name.strip(), is_default=is_first)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def upsert_position(
    db: Session,
    portfolio: Portfolio,
    ticker: str,
    quantity: float,
    avg_price: float | None,
    note: str | None,
) -> PortfolioPosition:
    asset = db.scalar(select(Asset).where(Asset.ticker == ticker.upper()))
    if asset is None:
        raise ValueError(f"Ativo {ticker!r} não está no universo.")
    pos = db.scalar(
        select(PortfolioPosition).where(
            PortfolioPosition.portfolio_id == portfolio.id,
            PortfolioPosition.asset_id == asset.id,
        )
    )
    if pos is None:
        pos = PortfolioPosition(portfolio_id=portfolio.id, asset_id=asset.id)
        db.add(pos)
    pos.quantity = quantity
    pos.avg_price = avg_price
    pos.note = note
    db.commit()
    snapshot_portfolio(db, portfolio)
    return pos


def remove_position(db: Session, portfolio: Portfolio, ticker: str) -> bool:
    asset = db.scalar(select(Asset).where(Asset.ticker == ticker.upper()))
    if asset is None:
        return False
    pos = db.scalar(
        select(PortfolioPosition).where(
            PortfolioPosition.portfolio_id == portfolio.id,
            PortfolioPosition.asset_id == asset.id,
        )
    )
    if pos is None:
        return False
    db.delete(pos)
    db.commit()
    snapshot_portfolio(db, portfolio)
    return True


def snapshot_portfolio(db: Session, portfolio: Portfolio, on: date | None = None) -> None:
    """Append-only: um snapshot por (carteira, data). Atualiza se já existir hoje."""
    db.refresh(portfolio)
    summary = compute_summary(db, portfolio)
    if not summary.positions:
        return
    day = on or summary.as_of or date.today()
    row = db.scalar(
        select(PortfolioSnapshot).where(
            PortfolioSnapshot.portfolio_id == portfolio.id, PortfolioSnapshot.date == day
        )
    )
    if row is None:
        row = PortfolioSnapshot(portfolio_id=portfolio.id, date=day)
        db.add(row)
    row.total_value = summary.total_value
    row.total_cost = summary.total_cost
    row.result_abs = summary.result_abs
    row.result_pct = summary.result_pct
    row.positions_json = {
        p.ticker: {"q": p.quantity, "v": p.value, "w": p.weight} for p in summary.positions
    }
    row.computed_at = utcnow()
    db.commit()


def snapshot_all(db: Session) -> int:
    n = 0
    for p in list_portfolios(db):
        snapshot_portfolio(db, p)
        n += 1
    return n
