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
_full_refresh_lock = threading.Lock()
_full_refresh_running = False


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


@dataclass(slots=True)
class FullRefreshSummary:
    """Mesmo pipeline do CLI `scripts.manage atualizar-tudo` (universo, mercado,
    fundamentos, CVM, market cap, valor justo, consenso, DY de BDR/ETF e carteira
    ótima) — usado pelo botão "Atualização completa" da interface."""

    universe_total: int = 0
    universe_created: int = 0
    universe_failed: bool = False
    market_status: str = "SKIPPED"
    fundamentals_status: str = "SKIPPED"
    fundamentals_updated: int = 0
    cvm_status: str = "SKIPPED"
    cvm_computed: int = 0
    asset_info_status: str = "SKIPPED"
    valuation_status: str = "SKIPPED"
    valuation_computed: int = 0
    consensus_status: str = "SKIPPED"
    consensus_computed: int = 0
    bdr_etf_dy_status: str = "SKIPPED"
    bdr_etf_dy_updated: int = 0

    @property
    def status(self) -> str:
        statuses = [
            self.market_status, self.fundamentals_status, self.cvm_status,
            self.asset_info_status, self.valuation_status, self.consensus_status,
            self.bdr_etf_dy_status,
        ]
        if self.universe_failed or any(s == "FAILED" for s in statuses):
            return "PARTIAL" if any(s == "SUCCESS" for s in statuses) else "FAILED"
        return "PARTIAL" if any(s == "PARTIAL" for s in statuses) else "SUCCESS"


def run_full_refresh(db: Session, *, triggered_by: str = "USER") -> FullRefreshSummary:
    """Atualização completa: universo, mercado, fundamentos, CVM, market cap,
    valor justo, consenso, DY de BDR/ETF e, por fim, a carteira quantitativa
    ótima (com os fundamentos já atualizados). Rede-intensivo — leva ~25-35 min.
    """
    from app.ingestion.consensus import refresh_consensus
    from app.ingestion.cvm_fundamentals import refresh_cvm_fundamentals
    from app.ingestion.fundamentals import refresh_fundamentals
    from app.ingestion.prices import refresh_asset_info
    from app.ingestion.valuation import refresh_valuation
    from app.ingestion.yahoo_fundamentals import refresh_bdr_etf_dividend_yield
    from app.services.data_sources import ensure_data_sources
    from app.services.model_portfolio_history import sync_optimal_benchmark
    from app.services.universe import build_universe

    ensure_data_sources(db)
    summary = FullRefreshSummary()

    uni = build_universe(db)
    summary.universe_total = uni.total
    summary.universe_created = uni.created
    summary.universe_failed = bool(uni.source_failures)

    s = refresh_all(db, triggered_by=triggered_by)
    summary.market_status = s.status

    f = refresh_fundamentals(db, triggered_by=triggered_by)
    summary.fundamentals_status = f.status
    summary.fundamentals_updated = f.updated

    cvm = refresh_cvm_fundamentals(db, triggered_by=triggered_by)
    summary.cvm_status = cvm.status
    summary.cvm_computed = cvm.computed

    info = refresh_asset_info(db, triggered_by=triggered_by)
    summary.asset_info_status = info.status

    val = refresh_valuation(db, triggered_by=triggered_by)
    summary.valuation_status = val.status
    summary.valuation_computed = val.computed

    cons = refresh_consensus(db, triggered_by=triggered_by)
    summary.consensus_status = cons.status
    summary.consensus_computed = cons.computed

    yf_fund = refresh_bdr_etf_dividend_yield(db, triggered_by=triggered_by)
    summary.bdr_etf_dy_status = yf_fund.status
    summary.bdr_etf_dy_updated = yf_fund.updated

    try:
        sync_optimal_benchmark(db)
    except Exception:  # noqa: BLE001 — não deve derrubar a atualização
        log.exception("full_refresh: sync_optimal_benchmark falhou")
        db.rollback()

    return summary


def full_refresh_running() -> bool:
    return _full_refresh_running


def run_full_refresh_in_background(session_factory, *, triggered_by: str = "USER") -> bool:
    """Dispara a atualização completa numa thread daemon. Retorna False se já
    houver uma em andamento (reentrância protegida, como `run_autorefresh_in_background`)."""
    global _full_refresh_running

    def _worker() -> None:
        global _full_refresh_running
        try:
            with session_factory() as db:
                summary = run_full_refresh(db, triggered_by=triggered_by)
            log.info(
                "full_refresh: %s — universo=%d (+%d) · mercado=%s · fundamentos=%s (%d) · "
                "cvm=%s (%d) · asset_info=%s · valuation=%s (%d) · consensus=%s (%d) · "
                "bdr_etf_dy=%s (%d)",
                summary.status, summary.universe_total, summary.universe_created,
                summary.market_status, summary.fundamentals_status, summary.fundamentals_updated,
                summary.cvm_status, summary.cvm_computed, summary.asset_info_status,
                summary.valuation_status, summary.valuation_computed,
                summary.consensus_status, summary.consensus_computed,
                summary.bdr_etf_dy_status, summary.bdr_etf_dy_updated,
            )
        except Exception:  # noqa: BLE001
            log.exception("full_refresh falhou")
        finally:
            with _full_refresh_lock:
                _full_refresh_running = False

    with _full_refresh_lock:
        if _full_refresh_running:
            return False
        _full_refresh_running = True
    threading.Thread(target=_worker, name="pif-full-refresh", daemon=True).start()
    return True
