"""Agendador de ingestão (APScheduler).

Fase 0: apenas macro, 2x por dia em dias úteis. Fases seguintes adicionam preços
do universo e varredura de documentos da CVM.

Roda como processo próprio:  python -m scripts.manage run-scheduler
"""

from __future__ import annotations

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import settings
from app.database import SessionLocal
from app.ingestion.macro import refresh_macro
from app.services.data_sources import ensure_data_sources

log = logging.getLogger("pif.scheduler")

TZ = settings.display_tz


def job_refresh_macro() -> None:
    log.info("scheduler: refresh_macro iniciado")
    with SessionLocal() as db:
        ensure_data_sources(db)
        result = refresh_macro(db, triggered_by="SCHEDULE")
    log.info("scheduler: refresh_macro %s (%d linhas)", result.status, result.rows)


def build_scheduler() -> BlockingScheduler:
    sched = BlockingScheduler(timezone=TZ)
    # Após a abertura (~13:05) e após o fechamento (~19:05) do pregão, dias úteis.
    sched.add_job(
        job_refresh_macro,
        CronTrigger(day_of_week="mon-fri", hour=13, minute=5, timezone=TZ),
        id="macro_afternoon",
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_refresh_macro,
        CronTrigger(day_of_week="mon-fri", hour=19, minute=5, timezone=TZ),
        id="macro_evening",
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
