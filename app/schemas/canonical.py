"""Schema canônico interno.

Toda fonte (Datajud, DJEN, qualquer tribunal) é traduzida para estes modelos
antes de tocar o banco. É o contrato da camada de anticorrupção.
"""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.dates import parse_datetime_tolerante


class MovimentoCanonical(BaseModel):
    model_config = ConfigDict(extra="ignore")

    codigo_tpu: int = Field(description="Código da Tabela Processual Unificada — chave estável.")
    nome: str | None = None
    data_hora: datetime
    complementos: list[dict] = Field(default_factory=list)

    @field_validator("data_hora", mode="before")
    @classmethod
    def _data(cls, v):
        return parse_datetime_tolerante(v)


class ProcessoCanonical(BaseModel):
    model_config = ConfigDict(extra="ignore")

    numero_cnj: str
    tribunal: str
    tribunal_alias: str
    grau: str | None = None
    classe_codigo: int | None = None
    classe_nome: str | None = None
    orgao_julgador: str | None = None
    sistema: str | None = None
    ultima_atualizacao: datetime | None = None
    movimentos: list[MovimentoCanonical] = Field(default_factory=list)

    @field_validator("ultima_atualizacao", mode="before")
    @classmethod
    def _data(cls, v):
        return parse_datetime_tolerante(v) if v else None


class PublicacaoCanonical(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id_comunicacao: str
    numero_cnj: str
    tribunal: str | None = None
    orgao: str | None = None
    tipo: str | None = None
    data_disponibilizacao: date | None = None
    data_publicacao: date | None = None
    teor: str | None = None
