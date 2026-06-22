"""Hashes determinísticos para detecção de mudança e idempotência."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def _canonical_json(obj: Any) -> str:
    """Serialização estável: chaves ordenadas, sem espaços supérfluos."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def hash_conteudo(doc: dict) -> str:
    """Hash do documento normalizado, ignorando metadados voláteis do Elasticsearch."""
    limpo = {k: v for k, v in doc.items() if not k.startswith("@") and k != "_score"}
    return hashlib.sha256(_canonical_json(limpo).encode("utf-8")).hexdigest()


def hash_movimento(codigo_tpu: int, data_hora: str, complementos: list | None) -> str:
    """Chave natural de um movimento — base da idempotência da linha do tempo."""
    base = _canonical_json([codigo_tpu, str(data_hora), complementos or []])
    return hashlib.sha256(base.encode("utf-8")).hexdigest()
