"""schema inicial

Revision ID: 0001
Revises:
Create Date: 2026-01-01 00:00:00
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "processos_monitorados",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("numero_cnj", sa.String(25), nullable=False),
        sa.Column("tribunal_alias", sa.String(40), nullable=False),
        sa.Column("oab", sa.String(20)),
        sa.Column("notificar_email", sa.String(255)),
        sa.Column("freq_horas", sa.Integer, nullable=False, server_default="6"),
        sa.Column("ativo", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_pm_numero", "processos_monitorados", ["numero_cnj"], unique=True)
    op.create_index("ix_pm_ativo", "processos_monitorados", ["ativo"])

    op.create_table(
        "processos",
        sa.Column("numero_cnj", sa.String(25), primary_key=True),
        sa.Column("tribunal", sa.String(40), nullable=False),
        sa.Column("tribunal_alias", sa.String(40), nullable=False),
        sa.Column("grau", sa.String(10)),
        sa.Column("classe_codigo", sa.Integer),
        sa.Column("classe_nome", sa.String(255)),
        sa.Column("orgao_julgador", sa.String(255)),
        sa.Column("sistema", sa.String(50)),
        sa.Column("ultima_atualizacao", sa.DateTime(timezone=True)),
        sa.Column("hash_conteudo", sa.String(64)),
        sa.Column("last_checked_at", sa.DateTime(timezone=True)),
        sa.Column("needs_review", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("review_motivo", sa.Text),
        sa.Column("raw_json", postgresql.JSONB, nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_proc_tribunal", "processos", ["tribunal"])
    op.create_index("ix_proc_last_checked", "processos", ["last_checked_at"])
    op.create_index("ix_proc_review", "processos", ["needs_review"])

    op.create_table(
        "movimentos",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("numero_cnj", sa.String(25), sa.ForeignKey("processos.numero_cnj", ondelete="CASCADE"), nullable=False),
        sa.Column("codigo_tpu", sa.Integer, nullable=False),
        sa.Column("nome", sa.String(500)),
        sa.Column("data_hora", sa.DateTime(timezone=True), nullable=False),
        sa.Column("complementos", postgresql.JSONB, server_default="[]"),
        sa.Column("hash_movimento", sa.String(64), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("numero_cnj", "hash_movimento", name="uq_movimento_natural"),
    )
    op.create_index("ix_mov_numero", "movimentos", ["numero_cnj"])
    op.create_index("ix_mov_codigo", "movimentos", ["codigo_tpu"])
    op.create_index("ix_movimento_processo_data", "movimentos", ["numero_cnj", "data_hora"])

    op.create_table(
        "publicacoes_dje",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("numero_cnj", sa.String(25), sa.ForeignKey("processos.numero_cnj", ondelete="CASCADE"), nullable=False),
        sa.Column("movimento_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("movimentos.id", ondelete="SET NULL")),
        sa.Column("id_comunicacao", sa.String(120), nullable=False),
        sa.Column("tribunal", sa.String(40)),
        sa.Column("orgao", sa.String(255)),
        sa.Column("tipo", sa.String(120)),
        sa.Column("data_disponibilizacao", sa.Date),
        sa.Column("data_publicacao", sa.Date),
        sa.Column("teor", sa.Text),
        sa.Column("raw_json", postgresql.JSONB, nullable=False),
        sa.Column("correlacionado", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("id_comunicacao", name="uq_publicacao_comunicacao"),
    )
    op.create_index("ix_pub_numero", "publicacoes_dje", ["numero_cnj"])
    op.create_index("ix_pub_comunicacao", "publicacoes_dje", ["id_comunicacao"])
    op.create_index("ix_pub_disp", "publicacoes_dje", ["data_disponibilizacao"])
    op.create_index("ix_pub_correlacionado", "publicacoes_dje", ["correlacionado"])

    # create_type=False impede o op.create_table de tentar criar o tipo de novo
    # (a criação fica só na chamada explícita abaixo, com checkfirst).
    dlq_status = postgresql.ENUM(
        "pendente", "resolvido", "morto", name="dlq_status", create_type=False
    )
    dlq_status.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "dlq_eventos",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tipo_evento", sa.String(80), nullable=False),
        sa.Column("payload", postgresql.JSONB, nullable=False),
        sa.Column("erro", sa.Text),
        sa.Column("tentativas", sa.Integer, nullable=False, server_default="0"),
        sa.Column("status", dlq_status, nullable=False, server_default="pendente"),
        sa.Column("proxima_tentativa", sa.DateTime(timezone=True)),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_dlq_tipo", "dlq_eventos", ["tipo_evento"])
    op.create_index("ix_dlq_retry", "dlq_eventos", ["status", "proxima_tentativa"])

    op.create_table(
        "audit_log",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("ts", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("ator", sa.String(80), nullable=False, server_default="sistema"),
        sa.Column("acao", sa.String(80), nullable=False),
        sa.Column("entidade", sa.String(80)),
        sa.Column("entidade_id", sa.String(120)),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True)),
        sa.Column("detalhe", postgresql.JSONB),
    )
    op.create_index("ix_audit_acao", "audit_log", ["acao"])
    op.create_index("ix_audit_entidade", "audit_log", ["entidade", "entidade_id"])
    op.create_index("ix_audit_correlation", "audit_log", ["correlation_id"])
    op.create_index("ix_audit_ts", "audit_log", ["ts"])


def downgrade() -> None:
    op.drop_table("audit_log")
    op.drop_table("dlq_eventos")
    postgresql.ENUM(name="dlq_status").drop(op.get_bind(), checkfirst=True)
    op.drop_table("publicacoes_dje")
    op.drop_table("movimentos")
    op.drop_table("processos")
    op.drop_table("processos_monitorados")
