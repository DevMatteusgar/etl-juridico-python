"""Interpreta o número único CNJ (Resolução CNJ 65/2008) e resolve o alias do Datajud.

Formato: NNNNNNN-DD.AAAA.J.TR.OOOO  (20 dígitos)
  J  = segmento do Judiciário
  TR = tribunal dentro do segmento
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_DIGITS = re.compile(r"\D")

# Justiça Estadual (J=8): TR -> UF (ordem alfabética por UF, Res. CNJ 65)
_ESTADUAL_TR_UF = {
    1: "ac", 2: "al", 3: "ap", 4: "am", 5: "ba", 6: "ce", 7: "dft", 8: "es",
    9: "go", 10: "ma", 11: "mt", 12: "ms", 13: "mg", 14: "pa", 15: "pb",
    16: "pr", 17: "pe", 18: "pi", 19: "rj", 20: "rn", 21: "rs", 22: "ro",
    23: "rr", 24: "sc", 25: "se", 26: "sp", 27: "to",
}

# Justiça Eleitoral (J=6): TR -> UF
_ELEITORAL_TR_UF = dict(_ESTADUAL_TR_UF)  # mesma ordenação por UF

# Tribunais superiores e segmentos com TR=00
_SUPERIORES = {
    "1": "stf",   # STF
    "3": "stj",   # STJ
}


@dataclass(frozen=True)
class NumeroCNJ:
    completo: str          # com máscara
    digitos: str           # só dígitos (como o Datajud indexa numeroProcesso)
    segmento: int
    tribunal: int
    ano: int
    alias: str             # ex.: api_publica_tjsp


def _so_digitos(numero: str) -> str:
    return _DIGITS.sub("", numero)


def _resolver_alias(j: int, tr: int) -> str:
    """Mapeia (segmento, tribunal) para o alias público do Datajud."""
    if j == 8:  # Estadual
        uf = _ESTADUAL_TR_UF.get(tr)
        if not uf:
            raise ValueError(f"tribunal estadual desconhecido: TR={tr:02d}")
        return f"api_publica_tj{uf}"
    if j == 4:  # Justiça Federal -> TRF1..TRF6
        if not 1 <= tr <= 6:
            raise ValueError(f"TRF desconhecido: TR={tr:02d}")
        return f"api_publica_trf{tr}"
    if j == 5:  # Justiça do Trabalho
        if tr == 0:
            return "api_publica_tst"
        return f"api_publica_trt{tr}"
    if j == 6:  # Justiça Eleitoral
        if tr == 0:
            return "api_publica_tse"
        uf = _ELEITORAL_TR_UF.get(tr)
        if not uf:
            raise ValueError(f"TRE desconhecido: TR={tr:02d}")
        return f"api_publica_tre-{uf}"
    if j == 7:  # Justiça Militar da União
        return "api_publica_stm"
    if j == 9:  # Justiça Militar Estadual
        militar = {13: "tjmmg", 21: "tjmrs", 26: "tjmsp"}.get(tr)
        if not militar:
            raise ValueError(f"justiça militar estadual desconhecida: TR={tr:02d}")
        return f"api_publica_{militar}"
    sup = _SUPERIORES.get(str(j))
    if sup:
        return f"api_publica_{sup}"
    raise ValueError(f"segmento não suportado: J={j}")


def parse_numero_cnj(numero: str) -> NumeroCNJ:
    """Valida e decompõe o número CNJ; resolve o alias do tribunal."""
    digitos = _so_digitos(numero)
    if len(digitos) != 20:
        raise ValueError(f"número CNJ deve ter 20 dígitos, recebido {len(digitos)}: {numero!r}")
    # NNNNNNN DD AAAA J TR OOOO  ->  7 2 4 1 2 4
    ano = int(digitos[9:13])
    j = int(digitos[13])
    tr = int(digitos[14:16])
    alias = _resolver_alias(j, tr)
    completo = (
        f"{digitos[0:7]}-{digitos[7:9]}.{digitos[9:13]}."
        f"{digitos[13]}.{digitos[14:16]}.{digitos[16:20]}"
    )
    return NumeroCNJ(completo=completo, digitos=digitos, segmento=j, tribunal=tr, ano=ano, alias=alias)
