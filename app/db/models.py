"""Modelos ORM — as seis tabelas do sistema.

Centrais:   processos_monitorados, processos, movimentos
Suporte:    publicacoes_dje, dlq_eventos, audit_log
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class ProcessoMonitorado(Base):
    """Quais processos acompanhar, com que frequência e para quem notificar."""

    __tablename__ = "processos_monitorados"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    numero_cnj: Mapped[str] = mapped_column(String(25), unique=True, index=True)
    tribunal_alias: Mapped[str] = mapped_column(String(40))
    oab: Mapped[str | None] = mapped_column(String(20), nullable=True)
    notificar_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    freq_horas: Mapped[int] = mapped_column(Integer, default=6)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Processo(Base):
    """Capa do processo: colunas normalizadas para consulta + documento bruto."""

    __tablename__ = "processos"

    numero_cnj: Mapped[str] = mapped_column(String(25), primary_key=True)
    tribunal: Mapped[str] = mapped_column(String(40), index=True)
    tribunal_alias: Mapped[str] = mapped_column(String(40))
    grau: Mapped[str | None] = mapped_column(String(10), nullable=True)
    classe_codigo: Mapped[int | None] = mapped_column(Integer, nullable=True)
    classe_nome: Mapped[str | None] = mapped_column(String(255), nullable=True)
    orgao_julgador: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sistema: Mapped[str | None] = mapped_column(String(50), nullable=True)
    data_ajuizamento: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    # Sinais de detecção de mudança
    ultima_atualizacao: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hash_conteudo: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    # Quarentena da normalização
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    review_motivo: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Documento bruto para auditoria e reprocessamento
    raw_json: Mapped[dict] = mapped_column(JSONB)

    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    movimentos: Mapped[list[Movimento]] = relationship(
        back_populates="processo", cascade="all, delete-orphan", lazy="selectin"
    )
    publicacoes: Mapped[list[PublicacaoDje]] = relationship(
        back_populates="processo", cascade="all, delete-orphan", lazy="selectin"
    )


class Movimento(Base):
    """Linha do tempo do processo. Idempotência via (numero_cnj, hash_movimento)."""

    __tablename__ = "movimentos"
    __table_args__ = (
        UniqueConstraint("numero_cnj", "hash_movimento", name="uq_movimento_natural"),
        Index("ix_movimento_processo_data", "numero_cnj", "data_hora"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    numero_cnj: Mapped[str] = mapped_column(
        String(25), ForeignKey("processos.numero_cnj", ondelete="CASCADE"), index=True
    )
    codigo_tpu: Mapped[int] = mapped_column(Integer, index=True)
    nome: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    complementos: Mapped[list] = mapped_column(JSONB, default=list)
    hash_movimento: Mapped[str] = mapped_column(String(64))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    processo: Mapped[Processo] = relationship(back_populates="movimentos")


class PublicacaoDje(Base):
    """Publicação do DJEN, opcionalmente correlacionada a um movimento."""

    __tablename__ = "publicacoes_dje"
    __table_args__ = (UniqueConstraint("id_comunicacao", name="uq_publicacao_comunicacao"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    numero_cnj: Mapped[str] = mapped_column(
        String(25), ForeignKey("processos.numero_cnj", ondelete="CASCADE"), index=True
    )
    movimento_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("movimentos.id", ondelete="SET NULL"), nullable=True
    )
    id_comunicacao: Mapped[str] = mapped_column(String(120), index=True)
    tribunal: Mapped[str | None] = mapped_column(String(40), nullable=True)
    orgao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tipo: Mapped[str | None] = mapped_column(String(120), nullable=True)
    data_disponibilizacao: Mapped[datetime | None] = mapped_column(Date, nullable=True, index=True)
    data_publicacao: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    teor: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_json: Mapped[dict] = mapped_column(JSONB)
    correlacionado: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    processo: Mapped[Processo] = relationship(back_populates="publicacoes")


class DlqStatus(str, enum.Enum):
    pendente = "pendente"
    resolvido = "resolvido"
    morto = "morto"


class DlqEvento(Base):
    """Fila morta com retry posterior controlado por backoff."""

    __tablename__ = "dlq_eventos"
    __table_args__ = (Index("ix_dlq_retry", "status", "proxima_tentativa"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    tipo_evento: Mapped[str] = mapped_column(String(80), index=True)
    payload: Mapped[dict] = mapped_column(JSONB)
    erro: Mapped[str | None] = mapped_column(Text, nullable=True)
    tentativas: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[DlqStatus] = mapped_column(Enum(DlqStatus, name="dlq_status"), default=DlqStatus.pendente)
    proxima_tentativa: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class AuditLog(Base):
    """Trilha de auditoria append-only, consultável por correlation_id."""

    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_entidade", "entidade", "entidade_id"),
        Index("ix_audit_correlation", "correlation_id"),
        Index("ix_audit_ts", "ts"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ator: Mapped[str] = mapped_column(String(80), default="sistema")
    acao: Mapped[str] = mapped_column(String(80), index=True)
    entidade: Mapped[str | None] = mapped_column(String(80), nullable=True)
    entidade_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    correlation_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    detalhe: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
