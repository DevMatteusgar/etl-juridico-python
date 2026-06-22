"""Barramento de eventos.

Interface `EventBus` desacopla o resto do sistema do broker concreto. A
implementação atual usa Redis Streams (consumer groups dão entrega
at-least-once + ack). Trocar por RabbitMQ é implementar a mesma interface.
"""
from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

import redis.asyncio as redis
from redis.exceptions import ResponseError, TimeoutError as RedisTimeoutError

from app.config import get_settings
from app.events.types import Evento

log = logging.getLogger(__name__)
settings = get_settings()


class EventBus(ABC):
    @abstractmethod
    async def publish(self, stream: str, evento: Evento) -> None: ...

    @abstractmethod
    async def ensure_group(self, stream: str, grupo: str) -> None: ...

    @abstractmethod
    def consume(self, stream: str, grupo: str, consumidor: str) -> AsyncIterator[tuple[str, Evento]]: ...

    @abstractmethod
    async def ack(self, stream: str, grupo: str, msg_id: str) -> None: ...

    @abstractmethod
    async def aclose(self) -> None: ...


class RedisStreamBus(EventBus):
    def __init__(self) -> None:
        self._r = redis.from_url(settings.redis_url)

    async def publish(self, stream: str, evento: Evento) -> None:
        await self._r.xadd(
            stream,
            evento.to_fields(),
            maxlen=settings.stream_maxlen,
            approximate=True,
        )

    async def ensure_group(self, stream: str, grupo: str) -> None:
        try:
            await self._r.xgroup_create(stream, grupo, id="0", mkstream=True)
        except ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

    async def consume(
        self, stream: str, grupo: str, consumidor: str
    ) -> AsyncIterator[tuple[str, Evento]]:
        await self.ensure_group(stream, grupo)
        # Conexão dedicada para leituras bloqueantes (não compartilha com publish/ack).
        # socket_timeout PRECISA ser maior que o block do XREADGROUP, senão o socket
        # expira durante o bloqueio do servidor ("Timeout reading from redis").
        block_ms = settings.stream_block_ms
        client = redis.from_url(
            settings.redis_url,
            socket_timeout=block_ms / 1000 + 15,
            socket_keepalive=True,
            health_check_interval=30,
        )
        # Começa drenando a PEL (mensagens já entregues a este consumidor mas não
        # confirmadas — ex.: sobreviventes de um crash anterior). Quando esvazia,
        # passa a ler apenas mensagens novas (">").
        cursor = "0"
        try:
            while True:
                try:
                    resp = await client.xreadgroup(
                        grupo, consumidor, {stream: cursor}, count=10, block=block_ms
                    )
                except RedisTimeoutError:
                    # Nenhuma mensagem dentro do block — situação normal, segue.
                    if cursor != ">":
                        cursor = ">"
                    continue
                except ResponseError:
                    # Grupo pode ter sido removido; recria e continua.
                    await self.ensure_group(stream, grupo)
                    continue
                except Exception as e:  # noqa: BLE001 — leitura resiliente
                    log.warning("erro lendo %s/%s: %s; retentando", stream, grupo, e)
                    await asyncio.sleep(1.0)
                    continue

                entregou = False
                for _stream, mensagens in resp or []:
                    for msg_id, fields in mensagens:
                        entregou = True
                        mid = msg_id.decode() if isinstance(msg_id, bytes) else msg_id
                        yield mid, Evento.from_fields(fields)

                # Sem nada na fatia de pendentes -> alterna para mensagens novas.
                if cursor != ">" and not entregou:
                    cursor = ">"
        finally:
            await client.aclose()

    async def ack(self, stream: str, grupo: str, msg_id: str) -> None:
        await self._r.xack(stream, grupo, msg_id)

    async def aclose(self) -> None:
        await self._r.aclose()


def make_bus() -> EventBus:
    return RedisStreamBus()
