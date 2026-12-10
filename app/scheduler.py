"""Agendamento da coleta automática (APScheduler, dentro do próprio servidor)."""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from . import db
from .collector import run_collection

log = logging.getLogger(__name__)
JOB_ID = "collect"
_scheduler: BackgroundScheduler | None = None


def _job():
    log.info("Coleta agendada iniciada")
    res = run_collection(trigger="agendada")
    log.info("Coleta agendada concluída: %s", res)


def start() -> None:
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler(daemon=True)
        _scheduler.start()
    reschedule()


def reschedule() -> None:
    if _scheduler is None:
        return
    s = db.get_settings()
    if _scheduler.get_job(JOB_ID):
        _scheduler.remove_job(JOB_ID)
    if s.get("schedule_enabled") == "true":
        hours = max(0.25, float(s.get("schedule_hours") or 6))
        _scheduler.add_job(_job, "interval", minutes=int(hours * 60), id=JOB_ID, max_instances=1, coalesce=True)


def next_run() -> str | None:
    if _scheduler is None:
        return None
    job = _scheduler.get_job(JOB_ID)
    return job.next_run_time.isoformat() if job and job.next_run_time else None


def shutdown() -> None:
    if _scheduler:
        _scheduler.shutdown(wait=False)
