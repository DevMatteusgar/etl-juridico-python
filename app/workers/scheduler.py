"""Agendador: dispara os ciclos de polling e o retry da DLQ."""
from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import get_settings
from app.events.bus import EventBus
from app.workers import dlq_retry, poller_datajud, poller_djen

log = logging.getLogger(__name__)
settings = get_settings()


def build_scheduler(bus: EventBus) -> AsyncIOScheduler:
    sched = AsyncIOScheduler(timezone="UTC")

    async def job_datajud() -> None:
        n = await poller_datajud.rodar_ciclo(bus, settings.poll_batch_size)
        if n:
            log.info("ciclo Datajud: %d processos verificados", n)

    async def job_djen() -> None:
        n = await poller_djen.rodar_ciclo(bus, settings.poll_batch_size)
        if n:
            log.info("ciclo DJEN: %d publicações emitidas", n)

    async def job_dlq() -> None:
        n = await dlq_retry.rodar_ciclo(bus)
        if n:
            log.info("DLQ: %d eventos reprocessados", n)

    sched.add_job(job_datajud, "interval", seconds=settings.poll_interval_datajud_s, id="poll_datajud")
    sched.add_job(job_djen, "interval", seconds=settings.poll_interval_djen_s, id="poll_djen")
    sched.add_job(job_dlq, "interval", seconds=settings.dlq_retry_interval_s, id="dlq_retry")
    return sched
