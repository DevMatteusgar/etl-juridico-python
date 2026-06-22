"""Modelos de entrada/saída da API HTTP."""
from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field


class RegistrarProcessoIn(BaseModel):
    numero_cnj: str = Field(examples=["0001234-56.2023.8.26.0100"])
    oab: str | None = None
    notificar_email: str | None = None
    freq_horas: int = 6


class ProcessoMonitoradoOut(BaseModel):
    id: uuid.UUID
    numero_cnj: str
    tribunal_alias: str
    ativo: bool
    freq_horas: int

    class Config:
        from_attributes = True


class MovimentoOut(BaseModel):
    codigo_tpu: int
    nome: str | None
    data_hora: datetime

    class Config:
        from_attributes = True


class PublicacaoOut(BaseModel):
    id_comunicacao: str
    tipo: str | None
    data_disponibilizacao: date | None
    data_publicacao: date | None
    correlacionado: bool

    class Config:
        from_attributes = True


class ProcessoOut(BaseModel):
    numero_cnj: str
    tribunal: str
    classe_nome: str | None
    orgao_julgador: str | None
    ultima_atualizacao: datetime | None
    last_checked_at: datetime | None
    needs_review: bool
    movimentos: list[MovimentoOut]
    publicacoes: list[PublicacaoOut]

    class Config:
        from_attributes = True


class AuditOut(BaseModel):
    ts: datetime
    ator: str
    acao: str
    entidade: str | None
    entidade_id: str | None
    correlation_id: uuid.UUID | None
    detalhe: dict | None

    class Config:
        from_attributes = True
