"""Parsing tolerante de datas — tribunais variam o formato."""
from __future__ import annotations

from datetime import datetime, timezone

_FORMATOS = (
    "%Y-%m-%dT%H:%M:%S.%fZ",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y",
)


def parse_datetime_tolerante(valor) -> datetime:
    """Converte uma string/datetime heterogênea em datetime tz-aware (UTC)."""
    if isinstance(valor, datetime):
        return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)
    if valor is None:
        raise ValueError("data ausente")
    s = str(valor).strip()
    # ISO com offset (ex.: 2023-01-01T10:00:00-03:00)
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in _FORMATOS:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    raise ValueError(f"formato de data não reconhecido: {valor!r}")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
