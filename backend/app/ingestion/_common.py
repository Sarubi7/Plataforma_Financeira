"""Helpers compartilhados pelos jobs de ingestão de indicadores."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MarketIndicator, MarketIndicatorHistory


def last_ref_date(db: Session, indicator_id: int) -> date | None:
    return db.scalar(
        select(MarketIndicatorHistory.ref_date)
        .where(MarketIndicatorHistory.indicator_id == indicator_id)
        .order_by(MarketIndicatorHistory.ref_date.desc())
        .limit(1)
    )


def upsert_indicator_history(
    db: Session,
    *,
    code: str,
    name: str,
    unit: str,
    category: str,
    points: list[tuple[date, float]],
    source_id: int | None,
    fetched_at: datetime,
) -> int:
    """Insere pontos novos, atualiza revisados, recalcula o 'latest'.

    Retorna o número de linhas gravadas/atualizadas.
    """
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == code))
    if ind is None:
        ind = MarketIndicator(code=code, name=name, unit=unit, category=category)
        db.add(ind)
        db.flush()
    ind.name, ind.unit, ind.category, ind.source_id = name, unit, category, source_id

    existing = {
        h.ref_date: h
        for h in db.scalars(
            select(MarketIndicatorHistory).where(
                MarketIndicatorHistory.indicator_id == ind.id
            )
        )
    }

    written = 0
    for ref, value in points:
        row = existing.get(ref)
        if row is None:
            db.add(
                MarketIndicatorHistory(
                    indicator_id=ind.id,
                    ref_date=ref,
                    value=value,
                    source_id=source_id,
                    fetched_at=fetched_at,
                )
            )
            written += 1
        elif row.value != value:  # a fonte revisou o ponto
            row.value = value
            row.fetched_at = fetched_at
            written += 1

    ordered = sorted(points, key=lambda p: p[0])
    if ordered:
        (last_ref, last_val) = ordered[-1]
        prev_val = ordered[-2][1] if len(ordered) > 1 else None
        ind.latest_value = last_val
        ind.latest_ref_date = last_ref
        ind.latest_fetched_at = fetched_at
        ind.latest_change_pct = (
            (last_val / prev_val - 1) * 100 if prev_val else None
        )
    return written
