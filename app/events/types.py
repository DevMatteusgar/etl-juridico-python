"""Eventos de domínio que trafegam no barramento."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

# Nomes dos streams (tópicos)
STREAM_PROCESSO_ATUALIZADO = "processo.atualizado"
STREAM_PUBLICACAO_DETECTADA = "publicacao.detectada"

# Grupos de consumidores
GRUPO_PERSISTENCIA = "persistencia"
GRUPO_NOTIFICACAO = "notificacao"
GRUPO_CORRELACAO = "correlacao"


@dataclass
class Evento:
    """Envelope genérico. event_id é a chave de deduplicação (idempotência)."""

    tipo: str
    payload: dict
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_fields(self) -> dict[str, str]:
        import json

        return {
            "tipo": self.tipo,
            "event_id": self.event_id,
            "correlation_id": self.correlation_id,
            "payload": json.dumps(self.payload, ensure_ascii=False, default=str),
        }

    @classmethod
    def from_fields(cls, fields: dict) -> "Evento":
        import json

        def g(k: str) -> str:
            v = fields.get(k) or fields.get(k.encode())
            return v.decode() if isinstance(v, bytes) else v

        return cls(
            tipo=g("tipo"),
            event_id=g("event_id"),
            correlation_id=g("correlation_id"),
            payload=json.loads(g("payload")),
        )
