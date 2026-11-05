"""Carteira Quantitativa Ótima (Fase 7).

Modelo quantitativo — combina otimização de risco-retorno (máx. Sharpe) com o
filtro fundamentalista. NÃO é recomendação de investimento.
"""

from __future__ import annotations

import math
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.engines.model_portfolio import build_optimal_portfolio
from app.models import ModelPortfolioSnapshot
from app.schemas.model_portfolio import (
    OptimalPortfolioOut,
    SnapshotCompareOut,
    SnapshotCreateOut,
    SnapshotDetailOut,
    SnapshotSummaryOut,
)
from app.schemas.portfolio import PortfolioSummaryOut
from app.services import model_portfolio_history as hist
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
            db,
            p,
            h.ticker,
            float(qty),
            h.price,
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


@router.post("/optimal/sync-benchmark", response_model=PortfolioSummaryOut)
def sync_benchmark(db: Session = Depends(get_db)) -> PortfolioSummaryOut:
    """Recalcula a Carteira Quantitativa Ótima (até ~5 anos de histórico, no mínimo
    ~2) e rebalanceia a carteira-referência para os pesos atuais. Chamada pelo
    frontend sempre que a plataforma é aberta — idempotente e barata quando nada
    mudou desde a última chamada."""
    portfolio, _result = hist.sync_optimal_benchmark(db)

    from app.api.portfolio import _summary_out

    return _summary_out(db, svc.get_portfolio(db, portfolio.id))


@router.get("/optimal/benchmark", response_model=PortfolioSummaryOut)
def get_benchmark(db: Session = Depends(get_db)) -> PortfolioSummaryOut:
    """Carteira-referência já sincronizada (não recalcula — use POST .../sync-benchmark
    para isso). 404 se ainda não foi criada."""
    portfolio = hist.get_benchmark_portfolio(db)
    if portfolio is None:
        raise HTTPException(404, "Carteira-referência ainda não foi calculada.")

    from app.api.portfolio import _summary_out

    return _summary_out(db, svc.get_portfolio(db, portfolio.id))


# --------------------------------------------------------------------------- #
# Histórico (snapshots imutáveis) — comparar a carteira ao longo do tempo
# --------------------------------------------------------------------------- #
def _summary(s: ModelPortfolioSnapshot, perf: dict) -> SnapshotSummaryOut:
    top = sorted(s.weights.items(), key=lambda kv: -kv[1])[:5]
    return SnapshotSummaryOut(
        id=s.id,
        created_at=s.created_at,
        as_of=s.as_of,
        trigger=s.trigger,
        target_count=s.target_count,
        lookback_days=s.lookback_days,
        n_holdings=s.n_holdings,
        methodology_version=s.methodology_version,
        expected_return_pct=s.expected_return_pct,
        expected_volatility_pct=s.expected_volatility_pct,
        expected_sharpe=s.expected_sharpe,
        top_holdings=[t for t, _ in top],
        performance=perf,
    )


def _get(db: Session, snap_id: int) -> ModelPortfolioSnapshot:
    s = db.get(ModelPortfolioSnapshot, snap_id)
    if s is None:
        raise HTTPException(404, "Snapshot não encontrado.")
    return s


class SnapshotBody(BaseModel):
    assets: int = Field(12, ge=10, le=15)
    lookback: int = Field(504, ge=252, le=1260)


@router.post("/snapshots", response_model=SnapshotCreateOut, status_code=201)
def create_snapshot(body: SnapshotBody, db: Session = Depends(get_db)) -> SnapshotCreateOut:
    """Registra a carteira ótima de hoje no histórico (append-only). Se já existe uma
    foto idêntica (mesma data, parâmetros e pesos), devolve a existente."""
    result = build_optimal_portfolio(db, target_count=body.assets, lookback_days=body.lookback)
    try:
        snap, created = hist.save_snapshot(
            db, result, trigger="MANUAL", target_count=body.assets, lookback=body.lookback
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    perf = hist.performances(db, [snap])[snap.id]
    return SnapshotCreateOut(created=created, snapshot=_summary(snap, perf))


@router.get("/snapshots", response_model=list[SnapshotSummaryOut])
def list_snapshots(
    db: Session = Depends(get_db), limit: int = Query(200, ge=1, le=1000)
) -> list[SnapshotSummaryOut]:
    """Mais recentes primeiro, cada uma com o desempenho hipotético desde a sua data."""
    snaps = list(
        db.scalars(
            select(ModelPortfolioSnapshot)
            .order_by(ModelPortfolioSnapshot.as_of.desc(), ModelPortfolioSnapshot.id.desc())
            .limit(limit)
        )
    )
    perfs = hist.performances(db, snaps)
    return [_summary(s, perfs[s.id]) for s in snaps]


@router.get("/snapshots/compare", response_model=SnapshotCompareOut)
def compare_snapshots(a: int, b: int, db: Session = Depends(get_db)) -> SnapshotCompareOut:
    """Diferença entre dois snapshots (o mais antigo vira A, o mais novo B)."""
    sa, sb = _get(db, a), _get(db, b)
    if (sa.as_of, sa.id) > (sb.as_of, sb.id):
        sa, sb = sb, sa
    perfs = hist.performances(db, [sa, sb])
    diff = hist.compare(sa, sb)
    return SnapshotCompareOut(a=_summary(sa, perfs[sa.id]), b=_summary(sb, perfs[sb.id]), **diff)


@router.get("/snapshots/{snap_id}", response_model=SnapshotDetailOut)
def get_snapshot(snap_id: int, db: Session = Depends(get_db)) -> SnapshotDetailOut:
    s = _get(db, snap_id)
    perf = hist.performances(db, [s])[s.id]
    return SnapshotDetailOut(**_summary(s, perf).model_dump(), portfolio=s.payload)
