"""Entrypoint do processo de background.

Roda, no mesmo event loop: o agendador (pollers + retry da DLQ) e todos os
consumidores do barramento. Em produção você pode separar em processos
distintos — basta iniciar subconjuntos diferentes.
"""
from __future__ import annotations

import asyncio
import logging
import signal

from app.config import get_settings
from app.consumers import dje_correlation, notification, persistence
from app.consumers.base import run_consumer
from app.events.bus import make_bus
from app.events.types import (
    GRUPO_CORRELACAO,
    GRUPO_NOTIFICACAO,
    GRUPO_PERSISTENCIA,
    STREAM_PROCESSO_ATUALIZADO,
    STREAM_PUBLICACAO_DETECTADA,
)
from app.workers.scheduler import build_scheduler

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("worker")


async def main() -> None:
    bus = make_bus()

    # Garante os grupos antes de produzir/consumir
    await bus.ensure_group(STREAM_PROCESSO_ATUALIZADO, GRUPO_PERSISTENCIA)
    await bus.ensure_group(STREAM_PROCESSO_ATUALIZADO, GRUPO_NOTIFICACAO)
    await bus.ensure_group(STREAM_PUBLICACAO_DETECTADA, GRUPO_CORRELACAO)

    sched = build_scheduler(bus)
    sched.start()

    tarefas: list[asyncio.Task] = []

    def _supervisionar(nome, *args):
        """Cria a task e a reinicia se ela morrer com erro (auto-heal)."""
        def _on_done(t: asyncio.Task):
            if t.cancelled():
                return
            exc = t.exception()
            if exc is not None:
                log.error("consumidor %s caiu (%r); reiniciando em 2s", nome, exc)
                async def _restart():
                    await asyncio.sleep(2)
                    _supervisionar(nome, *args)
                asyncio.create_task(_restart())
        task = asyncio.create_task(run_consumer(*args))
        task.add_done_callback(_on_done)
        tarefas.append(task)

    _supervisionar("persistencia", bus, STREAM_PROCESSO_ATUALIZADO, GRUPO_PERSISTENCIA, "c1", persistence.handle)
    _supervisionar("notificacao", bus, STREAM_PROCESSO_ATUALIZADO, GRUPO_NOTIFICACAO, "c1", notification.handle)
    _supervisionar("correlacao", bus, STREAM_PUBLICACAO_DETECTADA, GRUPO_CORRELACAO, "c1", dje_correlation.handle)

    parar = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, parar.set)
        except NotImplementedError:
            pass

    log.info("worker iniciado: 3 consumidores + scheduler")
    await parar.wait()

    log.info("encerrando...")
    sched.shutdown(wait=False)
    for t in tarefas:
        t.cancel()
    await asyncio.gather(*tarefas, return_exceptions=True)
    await bus.aclose()


if __name__ == "__main__":
    asyncio.run(main())
