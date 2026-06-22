"""Poller do DJEN.

Para cada processo monitorado, consulta a API Comunica e emite
PublicacaoDetectada por publicação encontrada. A idempotência (id_comunicacao
único) garante que republicar a mesma comunicação não duplica nada.
"""
from __future__ import annotations

import logging
import uuid

from sqlalchemy import select

from app.clients.djen import DjenClient
from app.core.audit import auditar
from app.db.base import session_scope
from app.db.models import ProcessoMonitorado
from app.events.bus import EventBus
from app.events.types import STREAM_PUBLICACAO_DETECTADA, Evento

log = logging.getLogger(__name__)


async def rodar_ciclo(bus: EventBus, limite: int) -> int:
    async with session_scope() as session:
        monitorados = list(
            (
                await session.execute(
                    select(ProcessoMonitorado).where(ProcessoMonitorado.ativo.is_(True)).limit(limite)
                )
            ).scalars()
        )
    if not monitorados:
        return 0

    total = 0
    async with DjenClient() as client:
        for mon in monitorados:
            correlation_id = uuid.uuid4()
            try:
                publicacoes = await client.consultar_por_processo(mon.numero_cnj)
            except Exception:  # noqa: BLE001
                log.exception("falha DJEN em %s", mon.numero_cnj)
                continue
            for pub in publicacoes:
                evento = Evento(
                    tipo="publicacao.detectada",
                    correlation_id=str(correlation_id),
                    payload={"publicacao": pub.model_dump(mode="json")},
                )
                await bus.publish(STREAM_PUBLICACAO_DETECTADA, evento)
                total += 1
            async with session_scope() as session:
                await auditar(
                    session,
                    acao="djen_consultado",
                    entidade="processo",
                    entidade_id=mon.numero_cnj,
                    correlation_id=correlation_id,
                    detalhe={"publicacoes": len(publicacoes)},
                )
    return total
