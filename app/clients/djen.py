"""Cliente da API Comunica / DJEN (consulta pública de comunicações).

Endpoint nacional unificado dos diários. A consulta de comunicações já
publicadas é a via pública; operações de envio (não usadas aqui) exigem
credenciais do Corporativo do CNJ. Confirme os parâmetros no Swagger da PCP,
pois o contrato pode evoluir.
"""
from __future__ import annotations

import logging

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings
from app.schemas.canonical import PublicacaoCanonical

log = logging.getLogger(__name__)
settings = get_settings()


class DjenError(Exception):
    """Falha transitória — elegível para retry."""


def _to_canonical(item: dict, numero_cnj: str) -> PublicacaoCanonical | None:
    """Mapeia tolerante: a API expõe nomes variando entre versões."""
    id_com = (
        item.get("id")
        or item.get("hash")
        or item.get("idComunicacao")
        or item.get("numeroComunicacao")
    )
    if id_com is None:
        return None
    return PublicacaoCanonical(
        id_comunicacao=str(id_com),
        numero_cnj=numero_cnj,
        tribunal=item.get("siglaTribunal") or item.get("tribunal"),
        orgao=item.get("nomeOrgao") or item.get("orgao"),
        tipo=item.get("tipoComunicacao") or item.get("tipoDocumento") or item.get("tipo"),
        data_disponibilizacao=item.get("data_disponibilizacao") or item.get("dataDisponibilizacao"),
        data_publicacao=item.get("dataPublicacao") or item.get("data_publicacao"),
        teor=item.get("texto") or item.get("teor"),
    )


class DjenClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=settings.djen_base_url,
            timeout=settings.djen_timeout_s,
            headers={"Content-Type": "application/json"},
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> DjenClient:
        return self

    async def __aexit__(self, *exc) -> None:
        await self.aclose()

    @retry(
        retry=retry_if_exception_type(DjenError),
        stop=stop_after_attempt(settings.djen_max_retries),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True,
    )
    async def _get(self, params: dict) -> dict:
        try:
            resp = await self._client.get("/comunicacao", params=params)
        except httpx.TransportError as e:
            raise DjenError(f"transporte: {e}") from e
        if resp.status_code == 429 or resp.status_code >= 500:
            raise DjenError(f"status {resp.status_code}")
        resp.raise_for_status()
        return resp.json()

    async def consultar_por_processo(self, numero_cnj: str) -> list[PublicacaoCanonical]:
        """Lista publicações do DJEN para um número de processo (com máscara)."""
        params = {"numeroProcesso": numero_cnj, "pagina": 1, "itensPorPagina": 100}
        data = await self._get(params)
        itens = data.get("items") or data.get("content") or data.get("data") or []
        out: list[PublicacaoCanonical] = []
        for it in itens:
            pub = _to_canonical(it, numero_cnj)
            if pub:
                out.append(pub)
        return out
