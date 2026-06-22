"""Consumidor de persistência.

Faz upsert da capa e INSERT idempotente dos movimentos novos. Tudo numa
transação, junto da auditoria — 'aconteceu' e 'registramos que aconteceu'
são atômicos.
"""
from __future__ import annotations

import uuid

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import auditar
from app.core.dates import coerce_datetime, now_utc
from app.core.hashing import hash_movimento
from app.db.models import Movimento, Processo
from app.events.dlq import ErroPermanente
from app.events.types import Evento


async def _upsert_processo(session: AsyncSession, p: dict) -> None:
    valores = {
        "numero_cnj": p["numero_cnj"],
        "tribunal": p["tribunal"],
        "tribunal_alias": p["tribunal_alias"],
        "grau": p.get("grau"),
        "classe_codigo": p.get("classe_codigo"),
        "classe_nome": p.get("classe_nome"),
        "orgao_julgador": p.get("orgao_julgador"),
        "sistema": p.get("sistema"),
        "data_ajuizamento": coerce_datetime(p.get("data_ajuizamento")),
        "ultima_atualizacao": coerce_datetime(p.get("ultima_atualizacao")),
        "hash_conteudo": p["hash_conteudo"],
        "needs_review": p.get("needs_review", False),
        "review_motivo": p.get("review_motivo"),
        "raw_json": p["raw_json"],
        "last_checked_at": coerce_datetime(p.get("last_checked_at")) or now_utc(),
    }
    stmt = pg_insert(Processo).values(**valores)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Processo.numero_cnj],
        set_={k: stmt.excluded[k] for k in valores if k != "numero_cnj"},
    )
    await session.execute(stmt)


# Postgres aceita no máximo 65535 parâmetros por comando. São 7 colunas por
# movimento, então lotes de 1000 linhas (7000 parâmetros) ficam bem abaixo do teto.
_MOV_COLUNAS = 7
_LOTE_MOVIMENTOS = 1000


async def _inserir_movimentos(session: AsyncSession, numero_cnj: str, movimentos: list[dict]) -> int:
    if not movimentos:
        return 0

    # Deduplica pela chave natural (numero_cnj, hash_movimento) já na memória —
    # a fonte às vezes repete o mesmo movimento no mesmo lote.
    vistos: set[str] = set()
    linhas: list[dict] = []
    for m in movimentos:
        dh = coerce_datetime(m.get("data_hora"))
        codigo = m.get("codigo_tpu")
        if dh is None or codigo is None:
            continue  # linha inutilizável é omitida, não derruba o lote
        complementos = m.get("complementos") or []
        h = hash_movimento(codigo, dh.isoformat(), complementos)
        if h in vistos:
            continue
        vistos.add(h)
        linhas.append(
            {
                "id": uuid.uuid4(),
                "numero_cnj": numero_cnj,
                "codigo_tpu": codigo,
                "nome": m.get("nome"),
                "data_hora": dh,
                "complementos": complementos,
                "hash_movimento": h,
            }
        )
    if not linhas:
        return 0

    # Insere em lotes para respeitar o limite de parâmetros do Postgres.
    inseridos = 0
    for i in range(0, len(linhas), _LOTE_MOVIMENTOS):
        lote = linhas[i : i + _LOTE_MOVIMENTOS]
        stmt = pg_insert(Movimento).values(lote)
        stmt = stmt.on_conflict_do_nothing(constraint="uq_movimento_natural")
        res = await session.execute(stmt)
        inseridos += res.rowcount or 0
    return inseridos


async def handle(session: AsyncSession, evento: Evento) -> None:
    payload = evento.payload
    processo = payload.get("processo")
    if not processo or "numero_cnj" not in processo:
        raise ErroPermanente("payload sem processo/numero_cnj")

    numero = processo["numero_cnj"]
    await _upsert_processo(session, processo)
    inseridos = await _inserir_movimentos(session, numero, payload.get("movimentos_novos", []))

    await auditar(
        session,
        acao="processo_persistido",
        entidade="processo",
        entidade_id=numero,
        correlation_id=uuid.UUID(evento.correlation_id),
        detalhe={"tipo": payload.get("tipo"), "movimentos_inseridos": inseridos},
    )
