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
from app.core.dates import parse_datetime_tolerante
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
        "ultima_atualizacao": parse_datetime_tolerante(p["ultima_atualizacao"])
        if p.get("ultima_atualizacao")
        else None,
        "hash_conteudo": p["hash_conteudo"],
        "needs_review": p.get("needs_review", False),
        "review_motivo": p.get("review_motivo"),
        "raw_json": p["raw_json"],
        "last_checked_at": parse_datetime_tolerante(p["last_checked_at"]),
    }
    stmt = pg_insert(Processo).values(**valores)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Processo.numero_cnj],
        set_={k: stmt.excluded[k] for k in valores if k != "numero_cnj"},
    )
    await session.execute(stmt)


async def _inserir_movimentos(session: AsyncSession, numero_cnj: str, movimentos: list[dict]) -> int:
    if not movimentos:
        return 0
    linhas = []
    for m in movimentos:
        dh = parse_datetime_tolerante(m["data_hora"])
        linhas.append(
            {
                "id": uuid.uuid4(),
                "numero_cnj": numero_cnj,
                "codigo_tpu": m["codigo_tpu"],
                "nome": m.get("nome"),
                "data_hora": dh,
                "complementos": m.get("complementos", []),
                "hash_movimento": hash_movimento(m["codigo_tpu"], dh.isoformat(), m.get("complementos")),
            }
        )
    stmt = pg_insert(Movimento).values(linhas)
    stmt = stmt.on_conflict_do_nothing(constraint="uq_movimento_natural")
    res = await session.execute(stmt)
    return res.rowcount or 0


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
