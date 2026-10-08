"""Validação e fingerprint de Idempotency-Key para operações financeiras."""

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

IDEMPOTENCY_KEY_MAX_LENGTH = 255
IDEMPOTENCY_RETENTION_HOURS = 24
IDEMPOTENCY_KEY_REQUIRED_MESSAGE = "Idempotency-Key obrigatoria para esta operacao"
IDEMPOTENCY_KEY_CONFLICT_MESSAGE = "Idempotency-Key ja utilizada com outra operacao"
_IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._~:-]{0,254}$")


def parse_idempotency_key(raw: str | None) -> str | None:
    """Aceita uma chave opaca, curta e composta apenas por caracteres seguros."""
    if raw is None:
        return None
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        value = value[1:-1]
    return value if _IDEMPOTENCY_KEY_RE.fullmatch(value) else None


def request_fingerprint(*, scope: str, payload: Mapping[str, Any], context: str = "") -> str:
    """Gera SHA-256 determinístico do escopo, payload e contexto da operação."""
    canonical = json.dumps(
        {"scope": scope, "payload": payload, "context": context},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def context_digest(value: str) -> str:
    """Resume contexto adicional sem propagar o valor original para outro serviço."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
