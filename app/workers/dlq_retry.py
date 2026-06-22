"""Worker de retry da DLQ.

Varre os eventos pendentes cujo backoff venceu e os republica no stream
original. Sucesso -> resolvido; falha -> reprograma (ou morto após o limite).
"""
from __future__ import annotations

import logging

from app.db.base import session_scope
from app.events.bus import EventBus
from app.events.dlq import buscar_para_retry, marcar_resolvido, reprogramar
from app.events.types import (
    STREAM_PROCESSO_ATUALIZADO,
    STREAM_PUBLICACAO_DETECTADA,
    Evento,
)

log = logging.getLogger(__name__)

_STREAM_POR_TIPO = {
    "processo.atualizado": STREAM_PROCESSO_ATUALIZADO,
    "processo.quarentena": STREAM_PROCESSO_ATUALIZADO,
    "publicacao.detectada": STREAM_PUBLICACAO_DETECTADA,
}


async def rodar_ciclo(bus: EventBus) -> int:
    async with session_scope() as session:
        pendentes = await buscar_para_retry(session)
        reprocessados = 0
        for registro in pendentes:
            stream = _STREAM_POR_TIPO.get(registro.tipo_evento)
            if stream is None:
                await reprogramar(session, registro, erro="tipo de evento sem stream mapeado")
                continue
            payload = dict(registro.payload)
            event_id = payload.pop("event_id", None)
            correlation_id = payload.pop("correlation_id", None)
            try:
                evento = Evento(tipo=registro.tipo_evento, payload=payload)
                if event_id:
                    evento.event_id = event_id
                if correlation_id:
                    evento.correlation_id = correlation_id
                await bus.publish(stream, evento)
                await marcar_resolvido(session, registro.id)
                reprocessados += 1
            except Exception as e:  # noqa: BLE001
                await reprogramar(session, registro, erro=f"{type(e).__name__}: {e}")
        return reprocessados
