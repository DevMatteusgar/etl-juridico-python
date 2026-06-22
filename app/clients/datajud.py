"""Cliente da API Pública do Datajud.

Autenticação por header `Authorization: APIKey <chave>`; um endpoint por
tribunal (`/api_publica_<alias>/_search`); query DSL do Elasticsearch com
paginação via `search_after`.
"""
from __future__ import annotations

import asyncio
import logging
import time

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


class DatajudError(Exception):
    """Falha transitória (rede/5xx/429) — elegível para retry."""


class RecursoNaoEncontrado(Exception):
    """O endpoint retornou 404 — tratar como 'processo não encontrado', sem retry."""


class _RateLimiter:
    """Limitador simples por janela: no máximo N chamadas por minuto."""

    def __init__(self, por_minuto: int) -> None:
        self._intervalo = 60.0 / max(por_minuto, 1)
        self._lock = asyncio.Lock()
        self._ultimo = 0.0

    async def aguardar(self) -> None:
        async with self._lock:
            agora = time.monotonic()
            espera = self._intervalo - (agora - self._ultimo)
            if espera > 0:
                await asyncio.sleep(espera)
            self._ultimo = time.monotonic()


class DatajudClient:
    def __init__(self) -> None:
        self._limiter = _RateLimiter(settings.datajud_rate_limit_per_min)
        self._client = httpx.AsyncClient(
            base_url=settings.datajud_base_url,
            timeout=settings.datajud_timeout_s,
            headers={
                "Authorization": f"APIKey {settings.datajud_api_key}",
                "Content-Type": "application/json",
            },
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> DatajudClient:
        return self

    async def __aexit__(self, *exc) -> None:
        await self.aclose()

    @retry(
        retry=retry_if_exception_type(DatajudError),
        stop=stop_after_attempt(settings.datajud_max_retries),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True,
    )
    async def _post(self, alias: str, body: dict) -> dict:
        await self._limiter.aguardar()
        try:
            resp = await self._client.post(f"/{alias}/_search", json=body)
        except httpx.TransportError as e:
            raise DatajudError(f"transporte: {e}") from e
        if resp.status_code == 429 or resp.status_code >= 500:
            raise DatajudError(f"status {resp.status_code}")
        if resp.status_code == 404:
            # Endpoint/índice inexistente ou tribunal sem a funcionalidade:
            # trata como 'não encontrado', sem retry (404 não muda ao repetir).
            raise RecursoNaoEncontrado(alias)
        resp.raise_for_status()
        return resp.json()

    async def buscar_por_numero(self, alias: str, digitos: str) -> dict | None:
        """Retorna o _source do processo (sem máscara) ou None se não houver."""
        body = {"size": 1, "query": {"match": {"numeroProcesso": digitos}}}
        try:
            data = await self._post(alias, body)
        except RecursoNaoEncontrado:
            log.info("Datajud 404 em %s — tratando como processo não encontrado", alias)
            return None
        hits = data.get("hits", {}).get("hits", [])
        return hits[0]["_source"] if hits else None

    async def buscar_paginado(self, alias: str, query: dict, page_size: int = 100):
        """Itera todos os resultados de uma query com search_after.

        Útil para varreduras (ex.: todos os processos de uma classe/órgão).
        """
        search_after = None
        while True:
            body = {
                "size": page_size,
                "query": query,
                "sort": [{"@timestamp": {"order": "asc"}}, {"_id": "asc"}],
            }
            if search_after:
                body["search_after"] = search_after
            try:
                data = await self._post(alias, body)
            except RecursoNaoEncontrado:
                log.info("Datajud 404 em %s — varredura encerrada", alias)
                return
            hits = data.get("hits", {}).get("hits", [])
            if not hits:
                return
            for h in hits:
                yield h["_source"]
            search_after = hits[-1].get("sort")
            if not search_after:
                return
