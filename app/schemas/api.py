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
    oab: str | None = None
    notificar_email: str | None = None
    criado_em: datetime | None = None

    class Config:
        from_attributes = True


class ProcessoListItemOut(BaseModel):
    """Item da lista de monitorados, já enriquecido com dados da capa coletada."""

    numero_cnj: str
    tribunal_alias: str
    tribunal: str | None = None
    ativo: bool
    criado_em: datetime | None = None
    coletado: bool = False
    classe_nome: str | None = None
    data_ajuizamento: datetime | None = None
    ultima_atualizacao: datetime | None = None
    last_checked_at: datetime | None = None
    needs_review: bool = False
    total_movimentos: int = 0


class MovimentoOut(BaseModel):
    id: uuid.UUID
    codigo_tpu: int
    nome: str | None
    data_hora: datetime

    class Config:
        from_attributes = True


class PublicacaoOut(BaseModel):
    id_comunicacao: str
    tipo: str | None
    tribunal: str | None = None
    orgao: str | None = None
    data_disponibilizacao: date | None
    data_publicacao: date | None
    teor: str | None = None
    movimento_id: uuid.UUID | None = None
    correlacionado: bool

    class Config:
        from_attributes = True


class ProcessoOut(BaseModel):
    numero_cnj: str
    tribunal: str
    tribunal_alias: str | None = None
    grau: str | None = None
    classe_nome: str | None
    orgao_julgador: str | None
    sistema: str | None = None
    data_ajuizamento: datetime | None = None
    ultima_atualizacao: datetime | None
    last_checked_at: datetime | None
    needs_review: bool
    review_motivo: str | None = None
    movimentos: list[MovimentoOut]
    publicacoes: list[PublicacaoOut]

    class Config:
        from_attributes = True


class VerificacaoResultOut(BaseModel):
    numero_cnj: str
    encontrado: bool
    houve_mudanca: bool = False
    movimentos_novos: int = 0
    em_quarentena: bool = False
    mensagem: str


class NotificacaoOut(BaseModel):
    ts: datetime
    tipo: str  # movimentacao | verificacao | falha
    numero_cnj: str | None
    titulo: str
    detalhe: str | None = None
    correlation_id: uuid.UUID | None = None


class ResumoItemOut(BaseModel):
    """Item compacto para o painel ('últimos processos adicionados')."""

    numero_cnj: str
    tribunal_alias: str
    tribunal: str | None = None
    criado_em: datetime | None = None
    coletado: bool = False
    classe_nome: str | None = None
    total_movimentos: int = 0
    last_checked_at: datetime | None = None


class ProcessoNovidadeOut(BaseModel):
    """Processo que recebeu movimentação nova (após o cadastro) na janela."""

    numero_cnj: str
    tribunal_alias: str
    tribunal: str | None = None
    classe_nome: str | None = None
    novas: int = 0
    ultima: datetime | None = None


class ResumoOut(BaseModel):
    total_monitorados: int
    total_movimentos: int
    novas_movimentacoes: int
    processos_com_novidade: int = 0
    janela_dias: int = 7
    ultimos: list[ResumoItemOut] = []
    com_novidade: list[ProcessoNovidadeOut] = []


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
