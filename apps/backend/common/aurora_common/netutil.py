"""Utilitários HTTP puros (sem dependência de framework), fáceis de testar."""

import ipaddress
import json
from typing import Any
from urllib.parse import quote

from aurora_common.errors import AppError


def choose_client_ip(real_ip_header: str | None, peer_host: str | None) -> str | None:
    """IP a registrar: `X-Real-IP` definido pela firewall de borda e preservado pelo gateway, ou par TCP.

    O cabeçalho só é aceito se for um IP válido: evita lixo/valores gigantes
    forjados por quem alcançar o serviço direto.
    """
    if real_ip_header:
        candidate = real_ip_header.strip()
        try:
            ipaddress.ip_address(candidate)
        except ValueError:
            return peer_host
        return candidate
    return peer_host


def encode_uri_component(value: str) -> str:
    """Equivalente ao `encodeURIComponent` do JavaScript."""
    return quote(value, safe="!~*'()")


def json_object_from_body(content_type: str | None, raw: bytes) -> dict[str, Any]:
    """Interpreta o corpo como objeto JSON, com a mesma leniência do `express.json()`.

    - Content-Type que não seja JSON, corpo vazio ou JSON que não seja objeto
      viram `{}`: a rota responde com o seu próprio "campos obrigatórios".
    - JSON malformado é um erro do cliente (400).
    """
    media_type = (content_type or "").split(";", 1)[0].strip().lower()
    if media_type != "application/json" or not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise AppError(400, "corpo da requisicao nao e um JSON valido") from exc
    return data if isinstance(data, dict) else {}
