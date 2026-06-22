"""Consumidor de notificação.

Avisa o interessado quando há movimentação nova. Aqui fica como stub logado;
plugue SMTP, webhook ou fila de mensageria conforme a necessidade.
"""
from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import auditar
from app.db.models import ProcessoMonitorado
from app.events.types import Evento

log = logging.getLogger(__name__)


async def _enviar(destino: str, numero_cnj: str, qtd: int) -> None:
    # Integração real entra aqui (SMTP / webhook / WhatsApp).
    log.info("NOTIFICAÇÃO -> %s | processo %s | %d movimento(s) novo(s)", destino, numero_cnj, qtd)


async def handle(session: AsyncSession, evento: Evento) -> None:
    payload = evento.payload
    numero = payload.get("processo", {}).get("numero_cnj")
    movimentos = payload.get("movimentos_novos", [])
    if not numero or not movimentos:
        return  # nada de novo para notificar

    mon = (
        await session.execute(
            select(ProcessoMonitorado).where(ProcessoMonitorado.numero_cnj == numero)
        )
    ).scalar_one_or_none()
    destino = (mon.notificar_email if mon else None) or "log"

    await _enviar(destino, numero, len(movimentos))
    await auditar(
        session,
        acao="notificacao_enviada",
        entidade="processo",
        entidade_id=numero,
        correlation_id=uuid.UUID(evento.correlation_id),
        detalhe={"destino": destino, "movimentos": len(movimentos)},
    )
