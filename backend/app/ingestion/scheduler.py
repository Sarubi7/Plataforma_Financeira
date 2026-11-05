"""Agendador de ingestão (APScheduler).

- Mercado (macro + índices + preços + snapshot de carteiras): 2x/dia, dias úteis.
- Fundamentos (Fundamentus + CVM + market cap): 1x/semana (domingo de manhã),
  quando novas demonstrações costumam já estar publicadas.

Roda como processo próprio:  python -m scripts.manage run-scheduler
"""

from __future__ import annotations

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import settings
from app.database import SessionLocal
from app.ingestion.refresh import refresh_all
from app.services.data_sources import ensure_data_sources

log = logging.getLogger("pif.scheduler")

TZ = settings.display_tz


def job_refresh_market() -> None:
    log.info("scheduler: refresh de mercado iniciado")
    with SessionLocal() as db:
        ensure_data_sources(db)
        summary = refresh_all(db, triggered_by="SCHEDULE")
    log.info(
        "scheduler: refresh %s (%d linhas; macro_ok=%s index_ok=%s skipped=%s)",
        summary.status,
        summary.rows,
        summary.macro_ok,
        summary.index_ok,
        list(summary.index_skipped),
    )


def job_refresh_fundamentals() -> None:
    log.info("scheduler: refresh de fundamentos iniciado")
    from app.ingestion.consensus import refresh_consensus
    from app.ingestion.cvm_fundamentals import refresh_cvm_fundamentals
    from app.ingestion.fii_fundamentals import refresh_fii_fundamentals
    from app.ingestion.fundamentals import refresh_fundamentals
    from app.ingestion.prices import refresh_asset_info
    from app.ingestion.valuation import refresh_valuation
    from app.ingestion.yahoo_fundamentals import refresh_bdr_etf_dividend_yield
    from app.services.universe import build_universe

    with SessionLocal() as db:
        ensure_data_sources(db)
        uni = build_universe(db)
        f = refresh_fundamentals(db, triggered_by="SCHEDULE")
        fii = refresh_fii_fundamentals(db, triggered_by="SCHEDULE")
        info = refresh_asset_info(db, triggered_by="SCHEDULE")
        cvm = refresh_cvm_fundamentals(db, triggered_by="SCHEDULE")
        val = refresh_valuation(db, triggered_by="SCHEDULE")
        cons = refresh_consensus(db, triggered_by="SCHEDULE")
        yf_fund = refresh_bdr_etf_dividend_yield(db, triggered_by="SCHEDULE")
    log.info(
        "scheduler: universo=%d (+%d) · fundamentus=%s (%d) · fii=%s (%d) · "
        "market_cap=%d · cvm=%s (%d) · valuation=%s (%d) · consensus=%s (%d) · "
        "bdr_etf_dy=%s (%d)",
        uni.total,
        uni.created,
        f.status,
        f.updated,
        fii.status,
        fii.updated,
        info.quotes_updated,
        cvm.status,
        cvm.computed,
        val.status,
        val.computed,
        cons.status,
        cons.computed,
        yf_fund.status,
        yf_fund.updated,
    )


def build_scheduler() -> BlockingScheduler:
    sched = BlockingScheduler(timezone=TZ)
    for hour, name in ((13, "refresh_afternoon"), (19, "refresh_evening")):
        sched.add_job(
            job_refresh_market,
            CronTrigger(day_of_week="mon-fri", hour=hour, minute=5, timezone=TZ),
            id=name,
            max_instances=1,
            coalesce=True,
        )
    sched.add_job(
        job_refresh_fundamentals,
        CronTrigger(day_of_week="sun", hour=7, minute=0, timezone=TZ),
        id="fundamentals_weekly",
        max_instances=1,
        coalesce=True,
    )
    return sched


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    sched = build_scheduler()
    log.info("scheduler: iniciando (tz=%s). Jobs: %s", TZ, [j.id for j in sched.get_jobs()])
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("scheduler: encerrado")


if __name__ == "__main__":
    main()
