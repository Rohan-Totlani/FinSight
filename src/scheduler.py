"""Scheduling helpers using APScheduler."""
from __future__ import annotations

import logging
from datetime import datetime, time as dtime
from typing import Any, Callable, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

logger = logging.getLogger(__name__)


def get_scheduler() -> BackgroundScheduler:
    """Return a BackgroundScheduler. If `SCHEDULER_DB_URL` is set in env, use a persistent SQLite jobstore."""
    from os import getenv

    db_url = getenv("SCHEDULER_DB_URL")
    if db_url:
        jobstores = {"default": SQLAlchemyJobStore(url=db_url)}
        sched = BackgroundScheduler(jobstores=jobstores)
    else:
        sched = BackgroundScheduler()
    sched.start()
    return sched


def schedule_summary(scheduler: BackgroundScheduler, func: Callable[..., Any], schedule: str, run_time: dtime, args: Optional[list] = None) -> str:
    """Schedule `func` with `schedule` in ("daily", "weekly") at `run_time`.

    Returns a job id string.
    """
    args = args or []
    if schedule == "daily":
        trigger = CronTrigger(hour=run_time.hour, minute=run_time.minute)
    elif schedule == "weekly":
        trigger = CronTrigger(day_of_week="mon", hour=run_time.hour, minute=run_time.minute)
    else:
        raise ValueError("Unsupported schedule: use 'daily' or 'weekly'")

    job = scheduler.add_job(func, trigger=trigger, args=args)
    logger.info("Scheduled job %s for %s at %s", job.id, schedule, run_time)
    return job.id
