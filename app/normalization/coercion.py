"""Coerção defensiva de campos heterogêneos vindos dos tribunais.

Princípios:
- **Nunca levante exceção** no caminho de normalização.
- **Nunca altere o dado de origem** — o bruto é preservado em ``raw_json``.
  Aqui apenas projetamos, da melhor forma possível, para o schema canônico.
- **Registre avisos** quando algo vier fora do padrão, para revisão posterior,
  sem interromper o processamento.

Cada tribunal/sistema pode mandar o mesmo campo como string, número, objeto
aninhado ({"nome": ...}) ou lista. As funções abaixo absorvem essas variações.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from app.core.dates import coerce_datetime


class Coletor:
    """Acumula avisos de normalização sem interromper o fluxo."""

    def __init__(self) -> None:
        self.avisos: list[str] = []

    def aviso(self, msg: str) -> None:
        if msg and msg not in self.avisos:
            self.avisos.append(msg)

    @property
    def motivo(self) -> str | None:
        return "; ".join(self.avisos) if self.avisos else None

    def __bool__(self) -> bool:
        return bool(self.avisos)


def pick(d: Any, *chaves: str) -> Any:
    """Primeiro valor não-nulo entre nomes de campo alternativos.

    Absorve a variação de nomenclatura entre sistemas (ex.: ``codigo`` vs
    ``codigoNacional``; ``numeroProcesso`` vs ``numero``).
    """
    if not isinstance(d, dict):
        return None
    for c in chaves:
        v = d.get(c)
        if v is not None and v != "":
            return v
    return None


def to_text(v: Any) -> str | None:
    """Texto a partir de string, número, objeto aninhado ({'nome'/'descricao'})
    ou lista (primeiro elemento). Vazio vira None."""
    if v is None:
        return None
    if isinstance(v, str):
        s = v.strip()
        return s or None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, dict):
        return to_text(pick(v, "nome", "descricao", "value", "label", "titulo"))
    if isinstance(v, (list, tuple)) and v:
        return to_text(v[0])
    return None


def to_int(v: Any) -> int | None:
    """Inteiro a partir de int, float, string numérica (tolera separadores) ou
    objeto aninhado ({'codigo': ...}). Não numérico vira None."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        return int(v)
    if isinstance(v, dict):
        return to_int(pick(v, "codigo", "codigoNacional", "id", "value"))
    if isinstance(v, str):
        s = v.strip().replace(".", "").replace(",", "").replace(" ", "")
        if s.lstrip("-").isdigit():
            return int(s)
    return None


def to_datetime(v: Any) -> datetime | None:
    return coerce_datetime(v)


def to_date(v: Any) -> date | None:
    dt = coerce_datetime(v)
    return dt.date() if dt else None


def ensure_list(v: Any) -> list:
    """Campo que pode vir como lista, objeto único ou ausente -> sempre lista."""
    if v is None:
        return []
    if isinstance(v, list):
        return v
    if isinstance(v, tuple):
        return list(v)
    return [v]
