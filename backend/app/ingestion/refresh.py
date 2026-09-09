"""Orquestrador de atualização (botão 'Atualizar Dados' e scheduler).

Fase 1: macro + índices + preços do universo (incremental). Market cap
(``refresh_asset_info``) é mais lento e roda separado — no seed e semanalmente.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.ingestion import macro as macro_job
from app.ingestion import market_indices as index_job
from app.ingestion import prices as price_job


@dataclass(slots=True)
class RefreshSummary:
    macro_ok: list[str] = field(default_factory=list)
    macro_failed: dict[str, str] = field(default_factory=dict)
    index_ok: list[str] = field(default_factory=list)
    index_failed: dict[str, str] = field(default_factory=dict)
    index_skipped: dict[str, str] = field(default_factory=dict)
    price_assets: int = 0
    price_quotes_updated: int = 0
    price_failed: list[str] = field(default_factory=list)
    rows: int = 0

    @property
    def status(self) -> str:
        hard_fail = bool(self.macro_failed or self.index_failed or self.price_failed)
        any_ok = bool(self.macro_ok or self.index_ok or self.price_quotes_updated)
        if hard_fail:
            return "PARTIAL" if any_ok else "FAILED"
        return "PARTIAL" if self.index_skipped else "SUCCESS"


def refresh_all(db: Session, *, triggered_by: str = "USER") -> RefreshSummary:
    macro_result = macro_job.refresh_macro(db, triggered_by=triggered_by)
    index_result = index_job.refresh_market_indices(db, triggered_by=triggered_by)
    price_result = price_job.refresh_prices(db, triggered_by=triggered_by)

    # após atualizar preços, registra o snapshot do dia de cada carteira
    try:
        from app.services.portfolio import snapshot_all

        snapshot_all(db)
    except Exception:  # noqa: BLE001 — snapshot não deve derrubar a atualização
        db.rollback()

    return RefreshSummary(
        macro_ok=macro_result.ok,
        macro_failed=macro_result.failed,
        index_ok=index_result.ok,
        index_failed=index_result.failed,
        index_skipped=index_result.skipped,
        price_assets=price_result.assets,
        price_quotes_updated=price_result.quotes_updated,
        price_failed=price_result.failed,
        rows=macro_result.rows + index_result.rows + price_result.bars_written,
    )
