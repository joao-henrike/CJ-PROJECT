"""Validações de tipo primitivas, com a semântica que os contratos da API herdaram do JavaScript."""

import math

MAX_BIGINT = 2**63 - 1  # maior valor que cabe em colunas BIGINT do PostgreSQL


def as_integer(value: object) -> int | None:
    """Equivalente ao `Number.isInteger` do JS: devolve o inteiro ou `None`.

    Aceita `int` e `float` sem parte fracionária (em JSON, `100.0` e `1e2` são o
    mesmo número que `100`); rejeita `bool`, texto, `NaN` e infinitos.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    return None


def as_positive_bigint(value: object) -> int | None:
    """Inteiro estritamente positivo que cabe num BIGINT (valores em centavos)."""
    number = as_integer(value)
    return number if number is not None and 0 < number <= MAX_BIGINT else None
