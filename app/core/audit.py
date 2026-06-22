"""Trilha de auditoria de negócio (append-only, consultável)."""
from __future__ import annotations

import uuid

from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog


async def auditar(
    session: AsyncSession,
    acao: str,
    *,
    entidade: str | None = None,
    entidade_id: str | None = None,
    correlation_id: uuid.UUID | None = None,
    ator: str = "sistema",
    detalhe: dict | None = None,
) -> None:
    """Registra uma ação do sistema na mesma transação do dado que a originou."""
    await session.execute(
        insert(AuditLog).values(
            acao=acao,
            entidade=entidade,
            entidade_id=entidade_id,
            correlation_id=correlation_id,
            ator=ator,
            detalhe=detalhe,
        )
    )
