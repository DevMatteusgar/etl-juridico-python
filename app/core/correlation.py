"""Correlaciona uma publicação do DJEN ao movimento correspondente do Datajud.

Heurística: mesmo processo + proximidade de datas dentro de uma janela.
Sem match claro, a publicação fica registrada sem vínculo — nunca forçada.
"""
from __future__ import annotations

from datetime import timedelta

from app.config import get_settings
from app.db.models import Movimento, PublicacaoDje

settings = get_settings()


def correlacionar(
    publicacao: PublicacaoDje,
    movimentos: list[Movimento],
) -> Movimento | None:
    """Escolhe o movimento mais próximo em data da disponibilização da publicação."""
    if publicacao.data_disponibilizacao is None or not movimentos:
        return None

    janela = timedelta(days=settings.correlacao_janela_dias)
    alvo = publicacao.data_disponibilizacao

    candidatos: list[tuple[timedelta, Movimento]] = []
    for m in movimentos:
        delta = abs(m.data_hora.date() - alvo)
        if delta <= janela:
            candidatos.append((delta, m))

    if not candidatos:
        return None
    candidatos.sort(key=lambda t: t[0])
    return candidatos[0][1]
