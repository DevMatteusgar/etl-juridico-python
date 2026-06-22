"""Consumidor de publicações do DJEN.

Persiste a publicação de forma idempotente (id_comunicacao único) e tenta
correlacioná-la ao movimento do Datajud dentro de uma janela de datas.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import auditar
from app.core.correlation import correlacionar
from app.core.dates import parse_datetime_tolerante
from app.db.models import Movimento, PublicacaoDje
from app.events.dlq import ErroPermanente
from app.events.types import Evento


def _parse_date(v):
    return parse_datetime_tolerante(v).date() if v else None


async def handle(session: AsyncSession, evento: Evento) -> None:
    pub = evento.payload.get("publicacao")
    if not pub or "id_comunicacao" not in pub or "numero_cnj" not in pub:
        raise ErroPermanente("payload sem publicação válida")

    numero = pub["numero_cnj"]
    pub_id = uuid.uuid4()
    valores = {
        "id": pub_id,
        "numero_cnj": numero,
        "id_comunicacao": str(pub["id_comunicacao"]),
        "tribunal": pub.get("tribunal"),
        "orgao": pub.get("orgao"),
        "tipo": pub.get("tipo"),
        "data_disponibilizacao": _parse_date(pub.get("data_disponibilizacao")),
        "data_publicacao": _parse_date(pub.get("data_publicacao")),
        "teor": pub.get("teor"),
        "raw_json": pub.get("raw_json", pub),
        "correlacionado": False,
    }
    stmt = (
        pg_insert(PublicacaoDje)
        .values(**valores)
        .on_conflict_do_nothing(constraint="uq_publicacao_comunicacao")
        .returning(PublicacaoDje.id)
    )
    inserted = (await session.execute(stmt)).scalar_one_or_none()
    if inserted is None:
        return  # já existia — idempotente

    # Correlaciona com movimentos do mesmo processo
    movimentos = list(
        (
            await session.execute(select(Movimento).where(Movimento.numero_cnj == numero))
        ).scalars()
    )
    registro = (
        await session.execute(select(PublicacaoDje).where(PublicacaoDje.id == pub_id))
    ).scalar_one()
    mov = correlacionar(registro, movimentos)
    if mov is not None:
        registro.movimento_id = mov.id
        registro.correlacionado = True

    await auditar(
        session,
        acao="publicacao_dje_persistida",
        entidade="publicacao",
        entidade_id=str(pub["id_comunicacao"]),
        correlation_id=uuid.UUID(evento.correlation_id),
        detalhe={"numero_cnj": numero, "correlacionado": mov is not None},
    )
