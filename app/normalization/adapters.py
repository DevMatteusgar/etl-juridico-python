"""Camada de anticorrupção (ACL) — defensiva e auto-recuperável.

Cada sistema de tribunal (PJe, eproc, SAJ, Projudi...) entrega o documento do
Datajud com variações de formato e de estrutura. Os adapters traduzem o bruto
para o schema canônico seguindo três regras:

1. **Normalize o que der.** Campo fora do padrão é coagido tolerantemente.
2. **Nunca perca o necessário.** O bruto original é sempre preservado em
   ``raw_json``; aqui só projetamos para as colunas normalizadas.
3. **Degrade, não quebre.** Um campo ou um movimento estranho gera *aviso* e,
   no máximo, é omitido — não derruba o processo inteiro. Quarentena fica
   reservada à única falha realmente crítica: número CNJ ilegível (é a chave).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.normalization.coercion import (
    Coletor,
    ensure_list,
    pick,
    to_datetime,
    to_int,
    to_text,
)
from app.normalization.numero_cnj import parse_numero_cnj
from app.schemas.canonical import MovimentoCanonical, ProcessoCanonical


@dataclass
class ResultadoNormalizacao:
    processo: ProcessoCanonical | None
    erro: str | None
    avisos: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.processo is not None

    @property
    def needs_review(self) -> bool:
        # Quando há quarentena (erro) também precisa de revisão.
        return bool(self.avisos) or self.erro is not None

    @property
    def review_motivo(self) -> str | None:
        if self.erro:
            return self.erro
        return "; ".join(self.avisos) if self.avisos else None


class AdapterBase:
    """Mapeia um _source do Datajud para o schema canônico.

    A forma padrão segue o layout documentado do Datajud; subclasses só
    sobrescrevem o que seu sistema faz diferente.
    """

    sistema = "default"

    # Nomes alternativos de campos, absorvendo variação entre sistemas.
    CHAVES_NUMERO = ("numeroProcesso", "numero", "numeroProcessoUnico")
    CHAVES_DATA_AJUIZAMENTO = ("dataAjuizamento", "dataDistribuicao", "dataAutuacao")
    CHAVES_ULTIMA_ATUALIZACAO = ("dataHoraUltimaAtualizacao", "dataUltimaAtualizacao")
    CHAVES_MOV_CODIGO = ("codigo", "codigoNacional", "codigoMovimentoCNJ")
    CHAVES_MOV_NOME = ("nome", "descricao", "movimentoNacional")
    CHAVES_MOV_DATA = ("dataHora", "data", "dataMovimento")
    CHAVES_MOV_COMPLEMENTOS = ("complementosTabelados", "complementos")

    def extrair_movimentos(self, raw: dict, c: Coletor) -> list[MovimentoCanonical]:
        movs: list[MovimentoCanonical] = []
        brutos = ensure_list(raw.get("movimentos"))
        pulados_codigo = 0
        pulados_data = 0
        for m in brutos:
            if not isinstance(m, dict):
                continue
            codigo = to_int(pick(m, *self.CHAVES_MOV_CODIGO))
            if codigo is None:
                pulados_codigo += 1
                continue  # sem código TPU é inutilizável para junção/diff
            data_hora = to_datetime(pick(m, *self.CHAVES_MOV_DATA))
            if data_hora is None:
                pulados_data += 1
                continue  # sem data utilizável não há como ordenar/correlacionar
            complementos = pick(m, *self.CHAVES_MOV_COMPLEMENTOS)
            movs.append(
                MovimentoCanonical(
                    codigo_tpu=codigo,
                    nome=to_text(pick(m, *self.CHAVES_MOV_NOME)),
                    data_hora=data_hora,
                    complementos=ensure_list(complementos) if isinstance(complementos, (list, dict)) else [],
                )
            )
        if pulados_codigo:
            c.aviso(f"{pulados_codigo} movimento(s) sem código TPU ignorado(s)")
        if pulados_data:
            c.aviso(f"{pulados_data} movimento(s) com data inválida ignorado(s)")
        return movs

    def to_canonical(self, raw: dict, c: Coletor) -> ProcessoCanonical:
        # Único campo realmente crítico: o número (é a chave natural).
        numero_bruto = pick(raw, *self.CHAVES_NUMERO)
        if numero_bruto is None:
            raise ValueError("documento sem número de processo")
        numero = parse_numero_cnj(numero_bruto)  # ValueError aqui -> quarentena

        classe = raw.get("classe")
        data_aj = to_datetime(pick(raw, *self.CHAVES_DATA_AJUIZAMENTO))
        if data_aj is None and pick(raw, *self.CHAVES_DATA_AJUIZAMENTO) is not None:
            c.aviso("dataAjuizamento em formato não reconhecido — omitida")
        ultima = to_datetime(pick(raw, *self.CHAVES_ULTIMA_ATUALIZACAO))

        return ProcessoCanonical(
            numero_cnj=numero.completo,
            tribunal=to_text(raw.get("tribunal")) or numero.alias,
            tribunal_alias=numero.alias,
            grau=to_text(raw.get("grau")),
            classe_codigo=to_int(classe if not isinstance(classe, dict) else pick(classe, "codigo", "codigoNacional")),
            classe_nome=to_text(classe),
            orgao_julgador=to_text(raw.get("orgaoJulgador")),
            sistema=to_text(raw.get("sistema")),
            data_ajuizamento=data_aj,
            ultima_atualizacao=ultima,
            movimentos=self.extrair_movimentos(raw, c),
        )


class AdapterPJe(AdapterBase):
    sistema = "PJe"


class AdapterEproc(AdapterBase):
    sistema = "eproc"


class AdapterSAJ(AdapterBase):
    sistema = "SAJ"
    # SAJ às vezes usa 'descricao' no lugar de 'nome' — já coberto pelas chaves
    # alternativas da base; mantido como ponto de extensão explícito.


_REGISTRY: dict[str, AdapterBase] = {
    a.sistema: a for a in (AdapterPJe(), AdapterEproc(), AdapterSAJ())
}
_DEFAULT = AdapterBase()


def _detectar_sistema(raw: dict) -> str:
    sistema = raw.get("sistema")
    if isinstance(sistema, dict):
        return (sistema.get("nome") or "").strip()
    return (to_text(sistema) or "").strip()


def normalizar(raw: dict) -> ResultadoNormalizacao:
    """Traduz o bruto para o canônico, escolhendo o adapter pelo sistema.

    Degrada com elegância: campos/movimentos fora do padrão viram avisos
    (needs_review) sem interromper. Só vai para quarentena quando o documento é
    estruturalmente inutilizável (sem número de processo legível) — caso em que
    o bruto continua preservado para inspeção manual.
    """
    if not isinstance(raw, dict):
        return ResultadoNormalizacao(processo=None, erro="documento não é um objeto JSON")

    c = Coletor()
    sistema = _detectar_sistema(raw)
    adapter = _REGISTRY.get(sistema, _DEFAULT)
    try:
        proc = adapter.to_canonical(raw, c)
    except Exception as e:  # noqa: BLE001 - rede ampla de segurança; bruto preservado
        return ResultadoNormalizacao(processo=None, erro=f"{type(e).__name__}: {e}", avisos=c.avisos)
    return ResultadoNormalizacao(processo=proc, erro=None, avisos=c.avisos)
