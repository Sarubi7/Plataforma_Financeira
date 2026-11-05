"""Orquestrador de atualização (botão 'Atualizar Dados' e scheduler).

Fase 1: macro + índices + preços do universo (incremental). Market cap
(``refresh_asset_info``) é mais lento e roda separado — no seed e semanalmente.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion import macro as macro_job
from app.ingestion import market_indices as index_job
from app.ingestion import prices as price_job
from app.models.base import utcnow
from app.models.logs import DataUpdateLog

log = logging.getLogger("pif.refresh")
_autorefresh_lock = threading.Lock()
_autorefresh_running = False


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

    # FII: DY/P/VP vêm em 1 requisição (fii_resultado.php) — barato, mantém atual.
    try:
        from app.ingestion.fii_fundamentals import refresh_fii_fundamentals

        refresh_fii_fundamentals(db, triggered_by=triggered_by)
    except Exception:  # noqa: BLE001
        db.rollback()

    # após atualizar preços, registra o snapshot do dia de cada carteira
    try:
        from app.services.portfolio import snapshot_all

        snapshot_all(db)
    except Exception:  # noqa: BLE001 — snapshot não deve derrubar a atualização
        db.rollback()

    # recalcula a Carteira Quantitativa Ótima, rebalanceia a carteira-referência e
    # registra a foto do dia no histórico (append-only; sem duplicar)
    try:
        from app.services.model_portfolio_history import sync_optimal_benchmark

        sync_optimal_benchmark(db)
    except Exception:  # noqa: BLE001 — histórico não deve derrubar a atualização
        log.exception("sync_optimal_benchmark da carteira ótima falhou")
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


def _prices_stale(db: Session, max_age_hours: float) -> bool:
    last = db.scalar(
        select(DataUpdateLog.finished_at)
        .where(DataUpdateLog.entity == "prices", DataUpdateLog.status.in_(("SUCCESS", "PARTIAL")))
        .order_by(DataUpdateLog.finished_at.desc())
        .limit(1)
    )
    if last is None:
        return True
    if last.tzinfo is None:
        from datetime import UTC

        last = last.replace(tzinfo=UTC)
    return utcnow() - last > timedelta(hours=max_age_hours)


def run_autorefresh_in_background(session_factory, *, triggered_by: str = "STARTUP") -> None:
    """Dispara um refresh de mercado numa thread daemon. Reentrância protegida."""
    global _autorefresh_running

    def _worker() -> None:
        global _autorefresh_running
        try:
            with session_factory() as db:
                summary = refresh_all(db, triggered_by=triggered_by)
            log.info("autorefresh: %s (%d linhas)", summary.status, summary.rows)
        except Exception:  # noqa: BLE001
            log.exception("autorefresh falhou")
        finally:
            with _autorefresh_lock:
                _autorefresh_running = False

    with _autorefresh_lock:
        if _autorefresh_running:
            return
        _autorefresh_running = True
    threading.Thread(target=_worker, name="pif-autorefresh", daemon=True).start()


def maybe_autorefresh_on_startup(session_factory) -> bool:
    """Chamada no lifespan. Retorna True se disparou um refresh."""
    from app.config import settings

    hours = settings.auto_refresh_on_startup_hours
    if hours <= 0 or settings.env == "test" or not settings.provider_yahoo_enabled:
        return False
    with session_factory() as db:
        if not _prices_stale(db, hours):
            return False
    log.info("autorefresh: preços desatualizados (> %sh) — atualizando em background", hours)
    run_autorefresh_in_background(session_factory)
    return True
