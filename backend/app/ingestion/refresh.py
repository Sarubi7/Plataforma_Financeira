"""Orquestrador de atualização (botão 'Atualizar Dados' e scheduler).

Fase 1: macro + índices/câmbio/commodities. Fases seguintes adicionam preços do
universo de ativos e recálculo incremental das métricas dependentes de preço.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.ingestion import macro as macro_job
from app.ingestion import market_indices as index_job


@dataclass(slots=True)
class RefreshSummary:
    macro_ok: list[str] = field(default_factory=list)
    macro_failed: dict[str, str] = field(default_factory=dict)
    index_ok: list[str] = field(default_factory=list)
    index_failed: dict[str, str] = field(default_factory=dict)
    index_skipped: dict[str, str] = field(default_factory=dict)
    rows: int = 0

    @property
    def status(self) -> str:
        if self.macro_failed or self.index_failed:
            ok = self.macro_ok or self.index_ok
            return "PARTIAL" if ok else "FAILED"
        return "PARTIAL" if self.index_skipped else "SUCCESS"


def refresh_all(db: Session, *, triggered_by: str = "USER") -> RefreshSummary:
    macro_result = macro_job.refresh_macro(db, triggered_by=triggered_by)
    index_result = index_job.refresh_market_indices(db, triggered_by=triggered_by)

    return RefreshSummary(
        macro_ok=macro_result.ok,
        macro_failed=macro_result.failed,
        index_ok=index_result.ok,
        index_failed=index_result.failed,
        index_skipped=index_result.skipped,
        rows=macro_result.rows + index_result.rows,
    )
