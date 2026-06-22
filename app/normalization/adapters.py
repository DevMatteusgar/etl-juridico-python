"""Camada de anticorrupção (ACL).

Cada sistema de tribunal (PJe, eproc, SAJ, Projudi...) entrega o documento do
Datajud com pequenas variações. Os adapters traduzem o bruto para o schema
canônico. Quando a tradução falha, o resultado é quarentena — nunca descarte.
"""
from __future__ import annotations

from dataclasses import dataclass

from pydantic import ValidationError

from app.normalization.numero_cnj import parse_numero_cnj
from app.schemas.canonical import MovimentoCanonical, ProcessoCanonical


@dataclass
class ResultadoNormalizacao:
    processo: ProcessoCanonical | None
    erro: str | None

    @property
    def ok(self) -> bool:
        return self.processo is not None


class AdapterBase:
    """Mapeia um _source do Datajud para o schema canônico.

    A forma padrão segue o layout documentado do Datajud; subclasses só
    sobrescrevem o que seu sistema faz diferente.
    """

    sistema = "default"

    def extrair_movimentos(self, raw: dict) -> list[MovimentoCanonical]:
        movs: list[MovimentoCanonical] = []
        for m in raw.get("movimentos", []) or []:
            codigo = m.get("codigo")
            if codigo is None:
                continue  # movimento sem código TPU é inutilizável para junção
            movs.append(
                MovimentoCanonical(
                    codigo_tpu=int(codigo),
                    nome=m.get("nome"),
                    data_hora=m.get("dataHora"),
                    complementos=m.get("complementosTabelados") or m.get("complementos") or [],
                )
            )
        return movs

    def to_canonical(self, raw: dict) -> ProcessoCanonical:
        numero = parse_numero_cnj(raw["numeroProcesso"])
        classe = raw.get("classe") or {}
        orgao = raw.get("orgaoJulgador") or {}
        sistema = raw.get("sistema") or {}
        return ProcessoCanonical(
            numero_cnj=numero.completo,
            tribunal=raw.get("tribunal") or numero.alias,
            tribunal_alias=numero.alias,
            grau=raw.get("grau"),
            classe_codigo=classe.get("codigo"),
            classe_nome=classe.get("nome"),
            orgao_julgador=orgao.get("nome"),
            sistema=sistema.get("nome"),
            ultima_atualizacao=raw.get("dataHoraUltimaAtualizacao"),
            movimentos=self.extrair_movimentos(raw),
        )


class AdapterPJe(AdapterBase):
    sistema = "PJe"


class AdapterEproc(AdapterBase):
    sistema = "eproc"


class AdapterSAJ(AdapterBase):
    sistema = "SAJ"

    def extrair_movimentos(self, raw: dict) -> list[MovimentoCanonical]:
        # Exemplo de divergência tratada: SAJ às vezes usa 'codigoNacional'.
        movs: list[MovimentoCanonical] = []
        for m in raw.get("movimentos", []) or []:
            codigo = m.get("codigo") or m.get("codigoNacional")
            if codigo is None:
                continue
            movs.append(
                MovimentoCanonical(
                    codigo_tpu=int(codigo),
                    nome=m.get("nome") or m.get("descricao"),
                    data_hora=m.get("dataHora"),
                    complementos=m.get("complementosTabelados") or [],
                )
            )
        return movs


_REGISTRY: dict[str, AdapterBase] = {
    a.sistema: a for a in (AdapterPJe(), AdapterEproc(), AdapterSAJ())
}
_DEFAULT = AdapterBase()


def _detectar_sistema(raw: dict) -> str:
    return ((raw.get("sistema") or {}).get("nome") or "").strip()


def normalizar(raw: dict) -> ResultadoNormalizacao:
    """Traduz o bruto para o canônico, escolhendo o adapter pelo sistema.

    Falha de validação não levanta exceção: devolve erro para quarentena.
    """
    sistema = _detectar_sistema(raw)
    adapter = _REGISTRY.get(sistema, _DEFAULT)
    try:
        return ResultadoNormalizacao(processo=adapter.to_canonical(raw), erro=None)
    except (ValidationError, ValueError, KeyError, TypeError) as e:
        return ResultadoNormalizacao(processo=None, erro=f"{type(e).__name__}: {e}")
