"""Carteiras recomendadas de consultores/corretoras — importadas de agregadores
públicos (Mais Retorno, Suno etc.). Ver app/services/external_portfolios.py.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.providers.base import DataNotFound, ProviderError, ProviderUnavailable
from app.schemas.external_portfolio import (
    ExternalPortfolioOut,
    ImportIn,
    ParsedHouseOut,
    PreviewImportIn,
    PreviewImportOut,
)
from app.services import external_portfolios as svc

router = APIRouter(prefix="/external-portfolios", tags=["external-portfolios"])


@router.post("/preview", response_model=PreviewImportOut)
def preview(body: PreviewImportIn, db: Session = Depends(get_db)) -> PreviewImportOut:
    try:
        parsed = svc.preview_import(db, body.url)
    except (ProviderUnavailable, DataNotFound, ProviderError) as exc:
        raise HTTPException(422, f"Não foi possível buscar a página: {exc}") from exc
    return PreviewImportOut(
        title=parsed.title,
        source_name=parsed.source_name,
        url=body.url,
        paragraphs_scanned=parsed.paragraphs_scanned,
        houses=[ParsedHouseOut(house=h.house, tickers=h.tickers) for h in parsed.houses],
    )


@router.post("/import", response_model=list[ExternalPortfolioOut])
def import_portfolios(body: ImportIn, db: Session = Depends(get_db)) -> list[ExternalPortfolioOut]:
    selections = [svc.HouseSelection(house=h.house, tickers=h.tickers) for h in body.houses]
    created = svc.save_import(
        db,
        url=body.url,
        source_name=body.source_name,
        reference_month=body.reference_month,
        houses=selections,
    )
    if not created:
        raise HTTPException(
            422,
            f"Nenhuma casa com {svc.MIN_TICKERS}+ ativos válidos selecionados — nada foi salvo.",
        )
    return _list_out(db)


@router.get("", response_model=list[ExternalPortfolioOut])
def list_external(db: Session = Depends(get_db)) -> list[ExternalPortfolioOut]:
    return _list_out(db)


def _list_out(db: Session) -> list[ExternalPortfolioOut]:
    rows = svc.list_external_portfolios(db)
    return [
        ExternalPortfolioOut(
            id=r.id,
            portfolio_id=r.portfolio_id,
            house=r.house,
            source_name=r.source_name,
            source_url=r.source_url,
            reference_month=r.reference_month,
            fetched_at=r.fetched_at,
            portfolio_name=r.portfolio.name,
            n_assets=len(r.portfolio.positions),
        )
        for r in rows
    ]
