"""Leitura de contadores na exposição de texto do Prometheus (`/metrics`)."""

import re

_LABEL = re.compile(r'(\w+="[^"]*")')


def metric_value(exposition: str, name: str, **labels: str) -> float:
    """Valor da série `name{labels}`; 0.0 se ela ainda não existir (como no Prometheus)."""
    wanted = {f'{key}="{value}"' for key, value in labels.items()}
    for line in exposition.splitlines():
        if line.startswith("#") or not line.startswith(name):
            continue
        series, _, value = line.rpartition(" ")
        if series.split("{", 1)[0] != name:
            continue
        if wanted <= set(_LABEL.findall(series)):
            return float(value)
    return 0.0
