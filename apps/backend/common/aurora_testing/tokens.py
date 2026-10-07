"""JWT montados "à mão", byte a byte como o `jsonwebtoken` do Node os emitia."""

import base64
import hashlib
import hmac
import json
import time
from typing import Any

_DIGESTS = {"HS256": hashlib.sha256, "HS384": hashlib.sha384, "HS512": hashlib.sha512}


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def node_style_token(payload: dict[str, Any], secret: str, alg: str = "HS256") -> str:
    """Assina `payload` exatamente como o jsonwebtoken (JSON compacto, base64url, HMAC)."""
    header = _b64(json.dumps({"alg": alg, "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    signature = hmac.new(secret.encode(), f"{header}.{body}".encode(), _DIGESTS[alg]).digest()
    return f"{header}.{body}.{_b64(signature)}"


def legacy_access_token(
    customer_id: int, username: str, secret: str, *, ttl_seconds: int = 3600, issued_at: int | None = None
) -> str:
    """Token de acesso do Node: `sub` NUMÉRICO + `customerId` + `username` + iat/exp."""
    now = int(time.time()) if issued_at is None else issued_at
    payload = {
        "sub": customer_id,
        "customerId": customer_id,
        "username": username,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    return node_style_token(payload, secret)
