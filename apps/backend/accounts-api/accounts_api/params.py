"""Leitura leniente de parâmetros de query/rota, com a semântica do `Number()` do JavaScript.

O Express nunca rejeitava `limit`/`offset` inválidos: valores não numéricos ou
zero caíam no padrão e o resto era limitado à faixa permitida. Isso é contrato.
"""

import math
import re

from accounts_api.domain import TRANSACTION_KINDS

DEFAULT_LIMIT = 25
MAX_LIMIT = 100
MAX_OFFSET = 2**31 - 1

_DECIMAL = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_INFINITY = {"Infinity": math.inf, "+Infinity": math.inf, "-Infinity": -math.inf}


def _js_number(raw: str | None) -> float | None:
    """`Number(raw)` para notação decimal; `None` representa `NaN`."""
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return 0.0
    if text in _INFINITY:
        return _INFINITY[text]
    return float(text) if _DECIMAL.fullmatch(text) else None


def parse_limit(raw: str | None) -> int:
    """`Math.min(Math.max(Number(x) || 25, 1), 100)`."""
    value = _js_number(raw)
    if value is None or value == 0:
        value = DEFAULT_LIMIT
    return int(min(max(value, 1), MAX_LIMIT))


def parse_offset(raw: str | None) -> int:
    """`Math.max(Number(x) || 0, 0)` (com teto para caber no OFFSET do Postgres)."""
    value = _js_number(raw)
    if value is None or value == 0:
        value = 0
    return int(min(max(value, 0), MAX_OFFSET))


def parse_kind(raw: str | None) -> str | None:
    """Filtro de extrato; qualquer valor fora da lista é ignorado (sem erro)."""
    return raw if raw in TRANSACTION_KINDS else None


def parse_transaction_id(raw: str) -> int | None:
    """Inteiro positivo ou `None` (o chamador responde 400 "identificador invalido")."""
    value = _js_number(raw)
    if value is None or not math.isfinite(value) or not value.is_integer() or value <= 0:
        return None
    return int(value)
