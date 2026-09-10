"""Carteira Quantitativa Ótima (Fase 7).

Modelo quantitativo — combina otimização de risco-retorno (máx. Sharpe) com o
filtro fundamentalista. NÃO é recomendação de investimento.
"""

from __future__ import annotations

import math
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.engines.model_portfolio import build_optimal_portfolio
from app.schemas.model_portfolio import OptimalPortfolioOut
from app.schemas.portfolio import PortfolioSummaryOut
from app.services import portfolio as svc

router = APIRouter(prefix="/model-portfolios", tags=["model-portfolios"])

_DISCLAIMER = (
    "Modelo quantitativo para fins informacionais. Retornos esperados são "
    "estimativas com erro elevado e desempenho passado não garante resultado "
    "futuro. Não constitui recomendação de investimento nem consultoria de "
    "valores mobiliários."
)


@router.get("/optimal", response_model=OptimalPortfolioOut)
def optimal(
    db: Session = Depends(get_db),
    assets: int = Query(12, ge=10, le=15, description="Número-alvo de ativos"),
    lookback: int = Query(504, ge=252, le=1260, description="Janela de histórico (pregões)"),
) -> OptimalPortfolioOut:
    result = build_optimal_portfolio(db, target_count=assets, lookback_days=lookback)
    return OptimalPortfolioOut(**asdict(result))


class ApplyBody(BaseModel):
    name: str = Field("Carteira Quantitativa Ótima", max_length=120)
    amount: float = Field(..., gt=0, description="Valor total a alocar (R$)")
    assets: int = Field(12, ge=10, le=15)
    lookback: int = Field(504, ge=252, le=1260)


@router.post("/optimal/apply", response_model=PortfolioSummaryOut, status_code=201)
def apply_optimal(body: ApplyBody, db: Session = Depends(get_db)) -> PortfolioSummaryOut:
    """Cria uma carteira real a partir do modelo, dimensionando as quantidades
    pelo valor informado e pelo preço mais recente de cada ativo."""
    result = build_optimal_portfolio(db, target_count=body.assets, lookback_days=body.lookback)
    if not result.data_ok or not result.holdings:
        raise HTTPException(422, result.note or "Não foi possível montar a carteira modelo.")

    p = svc.create_portfolio(db, body.name)
    created = 0
    for h in result.holdings:
        if not h.price or h.price <= 0:
            continue
        qty = math.floor((body.amount * h.weight_pct / 100) / h.price)
        if qty <= 0:
            continue
        svc.upsert_position(
            db, p, h.ticker, float(qty), h.price,
            note=f"Modelo quantitativo ({result.methodology_version}); peso-alvo {h.weight_pct}%",
        )
        created += 1
    if created == 0:
        db.delete(p)
        db.commit()
        raise HTTPException(422, "Valor insuficiente para adquirir ao menos 1 ativo do modelo.")

    from app.api.portfolio import _summary_out

    return _summary_out(db, svc.get_portfolio(db, p.id))


@router.get("/disclaimer")
def disclaimer() -> dict:
    return {"text": _DISCLAIMER}
