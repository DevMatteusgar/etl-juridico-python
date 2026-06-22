"""Dead-letter queue com retry posterior controlado.

Distingue falha transitória (volta para retry com backoff) de permanente
(vai direto para 'morto', sem queimar tentativas). A tabela dlq_eventos dá
auditabilidade; um worker republica os pendentes vencidos.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.dates import now_utc
from app.db.models import DlqEvento, DlqStatus
from app.events.types import Evento

log = logging.getLogger(__name__)
settings = get_settings()


class ErroPermanente(Exception):
    """Erro que não deve ser reprocessado (payload inválido, regra de negócio)."""


def _backoff(tentativas: int) -> timedelta:
    return timedelta(seconds=settings.dlq_backoff_base_s * (2 ** max(tentativas - 1, 0)))


async def registrar_falha(
    session: AsyncSession,
    evento: Evento,
    erro: Exception,
) -> None:
    """Grava o evento na DLQ classificando o destino."""
    permanente = isinstance(erro, ErroPermanente)
    status = DlqStatus.morto if permanente else DlqStatus.pendente
    proxima = None if permanente else now_utc() + _backoff(1)
    await session.execute(
        insert(DlqEvento).values(
            tipo_evento=evento.tipo,
            payload={"event_id": evento.event_id, "correlation_id": evento.correlation_id, **evento.payload},
            erro=f"{type(erro).__name__}: {erro}",
            tentativas=1,
            status=status,
            proxima_tentativa=proxima,
        )
    )
    log.warning("evento %s -> DLQ (%s): %s", evento.event_id, status.value, erro)


async def buscar_para_retry(session: AsyncSession, limite: int = 50) -> list[DlqEvento]:
    stmt = (
        select(DlqEvento)
        .where(DlqEvento.status == DlqStatus.pendente)
        .where(DlqEvento.proxima_tentativa <= now_utc())
        .order_by(DlqEvento.proxima_tentativa)
        .limit(limite)
        .with_for_update(skip_locked=True)
    )
    return list((await session.execute(stmt)).scalars().all())


async def marcar_resolvido(session: AsyncSession, dlq_id) -> None:
    await session.execute(
        update(DlqEvento).where(DlqEvento.id == dlq_id).values(status=DlqStatus.resolvido)
    )


async def reprogramar(session: AsyncSession, registro: DlqEvento, erro: str) -> None:
    tent = registro.tentativas + 1
    if tent >= settings.dlq_max_tentativas:
        await session.execute(
            update(DlqEvento)
            .where(DlqEvento.id == registro.id)
            .values(status=DlqStatus.morto, tentativas=tent, erro=erro)
        )
    else:
        await session.execute(
            update(DlqEvento)
            .where(DlqEvento.id == registro.id)
            .values(tentativas=tent, erro=erro, proxima_tentativa=now_utc() + _backoff(tent))
        )
