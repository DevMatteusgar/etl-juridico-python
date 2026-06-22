"""Detecção de mudança: o coração do 'só grava quando muda'.

Três sinais em ordem de custo:
  1. dataHoraUltimaAtualizacao  — comparação direta, mais barata
  2. hash de conteúdo            — pega mudanças que a data não refletiu
  3. diff de movimentos          — produz o delta a publicar
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.core.dates import parse_datetime_tolerante
from app.core.hashing import hash_conteudo, hash_movimento
from app.db.models import Processo
from app.schemas.canonical import MovimentoCanonical, ProcessoCanonical


@dataclass
class Mudanca:
    tipo: str  # "novo" | "atualizado"
    hash_conteudo: str
    movimentos_novos: list[MovimentoCanonical] = field(default_factory=list)


def _hashes_existentes(processo: Processo) -> set[str]:
    return {m.hash_movimento for m in processo.movimentos}


def detectar(
    canonical: ProcessoCanonical,
    raw: dict,
    armazenado: Processo | None,
) -> Mudanca | None:
    """Retorna a mudança a aplicar, ou None se nada mudou."""
    novo_hash = hash_conteudo(raw)

    if armazenado is None:
        return Mudanca(tipo="novo", hash_conteudo=novo_hash, movimentos_novos=canonical.movimentos)

    # Sinal 1: data de última atualização
    if canonical.ultima_atualizacao and armazenado.ultima_atualizacao:
        if canonical.ultima_atualizacao <= armazenado.ultima_atualizacao:
            # Reforço com hash, caso a data não tenha avançado mas o conteúdo sim
            if novo_hash == armazenado.hash_conteudo:
                return None

    # Sinal 2: hash de conteúdo
    if novo_hash == armazenado.hash_conteudo:
        return None

    # Sinal 3: diff de movimentos (idempotente por hash natural)
    existentes = _hashes_existentes(armazenado)
    novos = [
        m
        for m in canonical.movimentos
        if hash_movimento(m.codigo_tpu, m.data_hora.isoformat(), m.complementos) not in existentes
    ]
    return Mudanca(tipo="atualizado", hash_conteudo=novo_hash, movimentos_novos=novos)
