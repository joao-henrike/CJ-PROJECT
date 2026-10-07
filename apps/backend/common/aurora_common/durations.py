"""Interpretação de durações como `1h`, `30m`, `7d` (usada em JWT_EXPIRES_IN)."""

import re
from datetime import timedelta

_SECONDS_PER_UNIT: dict[str, int] = {
    "s": 1,
    "sec": 1,
    "secs": 1,
    "second": 1,
    "seconds": 1,
    "m": 60,
    "min": 60,
    "mins": 60,
    "minute": 60,
    "minutes": 60,
    "h": 3600,
    "hr": 3600,
    "hrs": 3600,
    "hour": 3600,
    "hours": 3600,
    "d": 86400,
    "day": 86400,
    "days": 86400,
    "w": 604800,
    "week": 604800,
    "weeks": 604800,
}
_PATTERN = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([a-z]*)\s*$", re.IGNORECASE)


def parse_duration(value: str | int | float | timedelta) -> timedelta:
    """Converte `'1h'`, `'30 minutes'`, `3600` (segundos) em `timedelta` positivo.

    Um número puro significa **segundos** (convenção do JWT). O `jsonwebtoken`
    do Node tratava a string `"3600"` como 3600 *milissegundos* — uma armadilha
    conhecida que não faz sentido reproduzir.
    """
    if isinstance(value, timedelta):
        result = value
    elif isinstance(value, bool):
        raise ValueError(f"duracao invalida: {value!r}")
    elif isinstance(value, (int, float)):
        result = timedelta(seconds=value)
    else:
        match = _PATTERN.match(value)
        unit = match.group(2).lower() if match else None
        if match is None or (unit and unit not in _SECONDS_PER_UNIT):
            raise ValueError(f"duracao invalida: {value!r} (use, por exemplo, '30m', '1h' ou '7d')")
        result = timedelta(seconds=float(match.group(1)) * _SECONDS_PER_UNIT.get(unit or "s", 1))

    if result.total_seconds() < 1:
        raise ValueError(f"duracao deve ser de pelo menos 1 segundo: {value!r}")
    return result
