"""Poller do Datajud.

Para cada processo monitorado vencido: consulta, normaliza, detecta mudança.
Sem mudança -> só atualiza last_checked_at (auditoria de verificação).
Com mudança -> publica ProcessoAtualizado no barramento.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.datajud import DatajudClient
from app.core.audit import auditar
from app.core.change_detector import detectar
from app.core.dates import now_utc
from app.core.hashing import hash_conteudo
from app.db.base import session_scope
from app.db.models import Processo, ProcessoMonitorado
from app.events.bus import EventBus
from app.events.types import STREAM_PROCESSO_ATUALIZADO, Evento
from app.normalization.adapters import normalizar
from app.normalization.numero_cnj import parse_numero_cnj
from app.schemas.canonical import ProcessoCanonical

log = logging.getLogger(__name__)


@dataclass
class ResultadoVerificacao:
    """Desfecho de uma verificação, devolvido para a API responder na hora."""

    encontrado: bool
    houve_mudanca: bool = False
    movimentos_novos: int = 0
    em_quarentena: bool = False
    tipo: str | None = None


async def _selecionar_lote(session: AsyncSession, limite: int) -> list[ProcessoMonitorado]:
    """Processos ativos mais defasados primeiro (NULLS FIRST = nunca verificados)."""
    sub = (
        select(Processo.numero_cnj, Processo.last_checked_at)
        .subquery()
    )
    stmt = (
        select(ProcessoMonitorado)
        .outerjoin(sub, sub.c.numero_cnj == ProcessoMonitorado.numero_cnj)
        .where(ProcessoMonitorado.ativo.is_(True))
        .order_by(sub.c.last_checked_at.asc().nullsfirst())
        .limit(limite)
    )
    return list((await session.execute(stmt)).scalars().all())


async def _marcar_verificado(session: AsyncSession, numero_cnj: str) -> None:
    await session.execute(
        update(Processo).where(Processo.numero_cnj == numero_cnj).values(last_checked_at=now_utc())
    )


def _payload_processo(
    canonical: ProcessoCanonical,
    raw: dict,
    novo_hash: str,
    last_checked: str,
    needs_review: bool = False,
    review_motivo: str | None = None,
) -> dict:
    return {
        "numero_cnj": canonical.numero_cnj,
        "tribunal": canonical.tribunal,
        "tribunal_alias": canonical.tribunal_alias,
        "grau": canonical.grau,
        "classe_codigo": canonical.classe_codigo,
        "classe_nome": canonical.classe_nome,
        "orgao_julgador": canonical.orgao_julgador,
        "sistema": canonical.sistema,
        "data_ajuizamento": canonical.data_ajuizamento.isoformat()
        if canonical.data_ajuizamento
        else None,
        "ultima_atualizacao": canonical.ultima_atualizacao.isoformat()
        if canonical.ultima_atualizacao
        else None,
        "hash_conteudo": novo_hash,
        "raw_json": raw,
        "last_checked_at": last_checked,
        "needs_review": needs_review,
        "review_motivo": review_motivo,
    }


async def _processar_um(
    client: DatajudClient, bus: EventBus, mon: ProcessoMonitorado
) -> ResultadoVerificacao:
    correlation_id = uuid.uuid4()
    numero = parse_numero_cnj(mon.numero_cnj)
    raw = await client.buscar_por_numero(mon.tribunal_alias, numero.digitos)

    async with session_scope() as session:
        await auditar(
            session,
            acao="verificacao_executada",
            entidade="processo",
            entidade_id=numero.completo,
            correlation_id=correlation_id,
            detalhe={"encontrado": raw is not None},
        )
        if raw is None:
            await _marcar_verificado(session, numero.completo)
            return ResultadoVerificacao(encontrado=False)

        resultado = normalizar(raw)
        last_checked = now_utc().isoformat()

        # Quarentena: normalização falhou -> persiste bruto + flag, não descarta
        if not resultado.ok:
            evento = Evento(
                tipo="processo.quarentena",
                correlation_id=str(correlation_id),
                payload={
                    "tipo": "quarentena",
                    "processo": {
                        "numero_cnj": numero.completo,
                        "tribunal": raw.get("tribunal") or numero.alias,
                        "tribunal_alias": numero.alias,
                        "hash_conteudo": hash_conteudo(raw),
                        "raw_json": raw,
                        "last_checked_at": last_checked,
                        "needs_review": True,
                        "review_motivo": resultado.erro,
                    },
                    "movimentos_novos": [],
                },
            )
            await bus.publish(STREAM_PROCESSO_ATUALIZADO, evento)
            await auditar(
                session,
                acao="quarentena",
                entidade="processo",
                entidade_id=numero.completo,
                correlation_id=correlation_id,
                detalhe={"motivo": resultado.erro},
            )
            return ResultadoVerificacao(encontrado=True, em_quarentena=True)

        canonical = resultado.processo
        armazenado = (
            await session.execute(select(Processo).where(Processo.numero_cnj == numero.completo))
        ).scalar_one_or_none()

        mudanca = detectar(canonical, raw, armazenado)
        if mudanca is None:
            await _marcar_verificado(session, numero.completo)
            await auditar(
                session,
                acao="sem_mudanca",
                entidade="processo",
                entidade_id=numero.completo,
                correlation_id=correlation_id,
            )
            return ResultadoVerificacao(encontrado=True, houve_mudanca=False)

    # Há mudança -> emite o evento fora da transação de leitura
    payload = {
        "tipo": mudanca.tipo,
        "processo": _payload_processo(
            canonical,
            raw,
            mudanca.hash_conteudo,
            last_checked,
            needs_review=resultado.needs_review,
            review_motivo=resultado.review_motivo,
        ),
        "movimentos_novos": [
            {
                "codigo_tpu": m.codigo_tpu,
                "nome": m.nome,
                "data_hora": m.data_hora.isoformat(),
                "complementos": m.complementos,
            }
            for m in mudanca.movimentos_novos
        ],
    }
    await bus.publish(
        STREAM_PROCESSO_ATUALIZADO, Evento(tipo="processo.atualizado", correlation_id=str(correlation_id), payload=payload)
    )
    log.info("processo %s: mudança detectada (%d movimentos novos)", numero.completo, len(mudanca.movimentos_novos))
    return ResultadoVerificacao(
        encontrado=True,
        houve_mudanca=True,
        movimentos_novos=len(mudanca.movimentos_novos),
        tipo=mudanca.tipo,
    )


async def rodar_ciclo(bus: EventBus, limite: int) -> int:
    """Executa um ciclo de varredura. Retorna quantos processos foram verificados."""
    async with session_scope() as session:
        lote = await _selecionar_lote(session, limite)
    if not lote:
        return 0
    async with DatajudClient() as client:
        for mon in lote:
            try:
                await _processar_um(client, bus, mon)
            except Exception:  # noqa: BLE001 — um processo ruim não derruba o ciclo
                log.exception("falha ao processar %s", mon.numero_cnj)
    return len(lote)
