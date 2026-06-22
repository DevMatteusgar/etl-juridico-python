"""Runner genérico de consumidor.

Encapsula o ciclo: consome -> deduplica -> processa em transação -> ack.
Falha vai para a DLQ (que passa a ser dona do retry) e a mensagem é "ackada"
para não redeliver infinitamente no broker.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.idempotency import Deduplicador
from app.db.base import session_scope
from app.events.bus import EventBus
from app.events.dlq import registrar_falha
from app.events.types import Evento

log = logging.getLogger(__name__)

Handler = Callable[[AsyncSession, Evento], Awaitable[None]]


async def _processar_mensagem(
    bus: EventBus,
    stream: str,
    grupo: str,
    msg_id: str,
    evento: Evento,
    handler: Handler,
    dedup: Deduplicador,
) -> None:
    if await dedup.ja_processado(grupo, evento.event_id):
        await bus.ack(stream, grupo, msg_id)
        return
    try:
        async with session_scope() as session:
            await handler(session, evento)
    except Exception as e:  # noqa: BLE001 — fronteira: falha vira DLQ
        log.exception("handler %s/%s falhou; enviando à DLQ", grupo, stream)
        try:
            async with session_scope() as session:
                await registrar_falha(session, evento, e)
        except Exception:  # noqa: BLE001
            # Não conseguiu nem gravar a DLQ: NÃO faz ack. A mensagem fica na PEL
            # e será reprocessada na próxima drenagem (no restart do consumidor).
            log.exception("falha ao gravar DLQ; mensagem mantida pendente p/ retry")
            return
    await bus.ack(stream, grupo, msg_id)


async def run_consumer(
    bus: EventBus,
    stream: str,
    grupo: str,
    consumidor: str,
    handler: Handler,
) -> None:
    dedup = Deduplicador()
    log.info("consumidor %s/%s iniciado em %s", grupo, consumidor, stream)
    try:
        async for msg_id, evento in bus.consume(stream, grupo, consumidor):
            try:
                await _processar_mensagem(bus, stream, grupo, msg_id, evento, handler, dedup)
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 — nenhuma mensagem derruba o consumidor
                log.exception("erro inesperado processando mensagem em %s/%s", grupo, stream)
    finally:
        await dedup.aclose()
