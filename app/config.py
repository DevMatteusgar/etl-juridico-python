"""Configuração central da aplicação, carregada de variáveis de ambiente."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Banco
    database_url: str = Field(
        default="postgresql+asyncpg://datajud:datajud@localhost:5432/datajud",
        description="DSN assíncrono do PostgreSQL (driver asyncpg).",
    )
    database_url_sync: str = Field(
        default="postgresql+psycopg://datajud:datajud@localhost:5432/datajud",
        description="DSN síncrono usado pelo Alembic.",
    )

    # Broker (Redis Streams)
    redis_url: str = Field(default="redis://localhost:6379/0")
    stream_maxlen: int = Field(default=50_000, description="Tamanho máximo aproximado de cada stream.")
    stream_block_ms: int = Field(
        default=5000, description="Tempo de bloqueio do XREADGROUP por leitura (ms)."
    )

    # Datajud
    datajud_base_url: str = Field(default="https://api-publica.datajud.cnj.jus.br")
    datajud_api_key: str = Field(
        # Chave PÚBLICA vigente, publicada abertamente pelo DPJ/CNJ na Wiki do Datajud
        # (https://datajud-wiki.cnj.jus.br/api-publica/acesso). Pode rotacionar a
        # qualquer momento; se receber 401, atualize por aqui ou via .env.
        default="cDZHYzlZa0JadVREZDJCendQbXY6SkJlTzNjLV9TRENyQk1RdnFKZGRQdw==",
        description="Chave pública do Datajud. Publicada na Wiki do CNJ; pode rotacionar.",
    )
    datajud_timeout_s: float = Field(default=30.0)
    datajud_max_retries: int = Field(default=5)
    datajud_rate_limit_per_min: int = Field(default=120)

    # DJEN / API Comunica
    djen_base_url: str = Field(default="https://comunicaapi.pje.jus.br/api/v1")
    djen_timeout_s: float = Field(default=30.0)
    djen_max_retries: int = Field(default=5)

    # Polling
    poll_interval_datajud_s: int = Field(default=300, description="Intervalo do scheduler do Datajud.")
    poll_interval_djen_s: int = Field(default=900)
    poll_batch_size: int = Field(default=50, description="Processos verificados por ciclo.")

    # DLQ
    dlq_max_tentativas: int = Field(default=6)
    dlq_retry_interval_s: int = Field(default=120)
    dlq_backoff_base_s: int = Field(default=30)

    # Correlação DJE <-> movimento
    correlacao_janela_dias: int = Field(default=5, description="Tolerância de datas na correlação.")

    log_level: str = Field(default="INFO")

    cors_origins: list[str] = Field(
        default=["*"], description="Origens permitidas para o front-end (CORS)."
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
