"""Fundamental Score — 0 a 100, explicável, baseado em regras.

4 pilares. Cada métrica é normalizada por PERCENTIL no universo (winsorizado
p5–p95). Métricas "quanto menor melhor" (endividamento) têm o percentil invertido.
O score é a média ponderada dos pilares com dado disponível (repesa quando falta).
Não usa valuation. Ver docs/01-metodologia.md §14.
"""

from __future__ import annotations

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import METHODOLOGY_VERSION
from app.models import Asset
from app.models.base import utcnow
from app.services.fundamentals import load_fundamentals, load_primary_fundamentals

# pilar -> (peso, [(métrica, invertida?)])
PILLARS: dict[str, tuple[float, list[tuple[str, bool]]]] = {
    "Rentabilidade": (0.30, [("roe", False), ("roic", False), ("net_margin", False)]),
    "Crescimento": (0.25, [("revenue_cagr_5y", False)]),
    "Endividamento": (0.25, [("net_debt_ebitda", True), ("current_ratio", False)]),
    "Consistência": (0.20, [("net_margin", False)]),  # proxy até termos histórico da CVM
}


def _percentiles(values: dict[int, float]) -> dict[int, float]:
    """Percentil winsorizado (p5–p95) -> 0..100."""
    if not values:
        return {}
    arr = np.array(list(values.values()), dtype=float)
    lo, hi = np.nanpercentile(arr, 5), np.nanpercentile(arr, 95)
    clipped = np.clip(arr, lo, hi)
    order = clipped.argsort().argsort()
    pct = (order + 1) / len(clipped) * 100
    return dict(zip(values.keys(), pct, strict=False))


def compute_fundamental_scores(db: Session) -> int:
    assets = list(db.scalars(select(Asset).where(Asset.is_active.is_(True))))
    asset_ids = [a.id for a in assets]
    fund = load_fundamentals(db, asset_ids)
    if not fund:
        return 0
    # fund (mesclado) é só leitura — o score é gravado na linha real da fonte primária.
    primary = load_primary_fundamentals(db, asset_ids)

    # percentis por métrica
    all_metrics = {m for _, metrics in PILLARS.values() for m, _ in metrics}
    metric_pct: dict[str, dict[int, float]] = {}
    for m in all_metrics:
        vals = {aid: getattr(f, m) for aid, f in fund.items() if getattr(f, m) is not None}
        metric_pct[m] = _percentiles(vals)

    written = 0
    for aid, f in fund.items():
        components = []
        weighted_sum = 0.0
        weight_used = 0.0
        for pillar, (weight, metrics) in PILLARS.items():
            parts = []
            inputs: dict[str, float | None] = {}
            for m, inverted in metrics:
                pct = metric_pct[m].get(aid)
                inputs[m] = getattr(f, m)
                if pct is not None:
                    parts.append(100 - pct if inverted else pct)
            if not parts:
                components.append(
                    {"pillar": pillar, "weight": weight, "raw": None,
                     "normalized": None, "inputs": inputs}
                )
                continue
            norm = float(np.mean(parts))
            components.append(
                {"pillar": pillar, "weight": weight, "raw": norm,
                 "normalized": norm, "inputs": inputs}
            )
            weighted_sum += norm * weight
            weight_used += weight

        score = round(weighted_sum / weight_used, 1) if weight_used else None
        row = primary[aid]
        row.fundamental_score = score
        row.score_components = {
            "methodology_version": METHODOLOGY_VERSION,
            "computed_at": utcnow().isoformat(),
            "components": components,
        }
        written += 1

    db.commit()
    return written


def score_band(score: float | None) -> str:
    if score is None:
        return "Sem dados"
    if score >= 75:
        return "Forte"
    if score >= 50:
        return "Acima da média"
    if score >= 30:
        return "Abaixo da média"
    return "Fraco"
