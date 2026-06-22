"""Deduplicação de eventos no nível da mensagem.

Complementa a idempotência por chave natural do banco: evita reprocessar o
mesmo event_id em entregas at-least-once. SETNX com TTL é barato e suficiente.
"""
from __future__ import annotations

import redis.asyncio as redis

from app.config import get_settings

settings = get_settings()
_TTL_S = 60 * 60 * 24 * 7  # 7 dias


class Deduplicador:
    def __init__(self) -> None:
        self._r = redis.from_url(settings.redis_url)

    async def ja_processado(self, grupo: str, event_id: str) -> bool:
        """Retorna True se já visto; marca como visto atomicamente caso contrário."""
        chave = f"dedup:{grupo}:{event_id}"
        novo = await self._r.set(chave, "1", nx=True, ex=_TTL_S)
        return not bool(novo)

    async def aclose(self) -> None:
        await self._r.aclose()
