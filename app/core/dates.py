"""Parsing tolerante de datas — tribunais variam muito o formato.

Objetivo: reconhecer praticamente qualquer representação real de data/hora sem
levantar exceção no caminho de normalização. O dado de origem nunca é alterado
(o bruto é preservado em raw_json); aqui só projetamos para datetime.
"""
from __future__ import annotations

from datetime import datetime, timezone

# dateutil é um fallback opcional e poderoso para formatos não previstos.
try:  # pragma: no cover - depende do ambiente
    from dateutil import parser as _dateutil_parser  # type: ignore
except Exception:  # pragma: no cover
    _dateutil_parser = None

_FORMATOS = (
    "%Y-%m-%dT%H:%M:%S.%fZ",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
    "%d-%m-%Y",
    # Formato básico ISO 8601 (sem separadores) que o Datajud usa em vários
    # campos, ex.: dataAjuizamento = 20230618234623 / 20230618T234623 / 20230618
    "%Y%m%d%H%M%S.%f",
    "%Y%m%dT%H%M%S",
    "%Y%m%d%H%M%S",
    "%Y%m%d%H%M",
    "%Y%m%d",
)


def _from_epoch(s: str) -> datetime | None:
    """Interpreta inteiros como epoch (s / ms / µs) pela contagem de dígitos.

    Datas no formato básico ISO de 8 (YYYYMMDD) e 14 (YYYYMMDDHHMMSS) dígitos já
    são tratadas pelos formatos acima; aqui cobrimos só comprimentos típicos de
    epoch (10, 13, 16), evitando ambiguidade.
    """
    nucleo = s.lstrip("-")
    if not nucleo.isdigit():
        return None
    n_digitos = len(nucleo)
    try:
        n = int(s)
        if n_digitos == 16:  # microssegundos
            return datetime.fromtimestamp(n / 1_000_000, tz=timezone.utc)
        if n_digitos == 13:  # milissegundos
            return datetime.fromtimestamp(n / 1000, tz=timezone.utc)
        if n_digitos in (10, 11, 12):  # segundos
            return datetime.fromtimestamp(n, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    return None


def parse_datetime_tolerante(valor) -> datetime:
    """Converte string/datetime heterogênea em datetime tz-aware (UTC).

    Levanta ValueError apenas quando nada reconhece o valor. Para um caminho que
    nunca deve falhar, use ``coerce_datetime``.
    """
    if isinstance(valor, datetime):
        return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)
    if valor is None:
        raise ValueError("data ausente")

    s = str(valor).strip()
    if not s:
        raise ValueError("data vazia")

    # 1) ISO com offset (ex.: 2023-01-01T10:00:00-03:00) e variações com 'Z'
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass

    # 2) Formatos explícitos (incluindo o básico ISO sem separadores)
    for fmt in _FORMATOS:
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    # 3) Epoch (segundos/ms/µs) por contagem de dígitos
    epoch = _from_epoch(s)
    if epoch is not None:
        return epoch

    # 4) Último recurso: dateutil, se disponível
    if _dateutil_parser is not None:
        try:
            dt = _dateutil_parser.parse(s)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except (ValueError, OverflowError, TypeError):
            pass

    raise ValueError(f"formato de data não reconhecido: {valor!r}")


def coerce_datetime(valor) -> datetime | None:
    """Versão que nunca levanta: devolve None quando não reconhece o valor."""
    if valor is None or valor == "":
        return None
    try:
        return parse_datetime_tolerante(valor)
    except (ValueError, TypeError):
        return None


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
