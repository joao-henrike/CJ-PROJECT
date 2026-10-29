"""Emissão e validação de JWT, compatível com os tokens que o Node já emitiu.

Compatibilidade (importante durante a virada Node -> Python, com tokens de 1h
ainda em circulação):

- Tokens legados têm `sub` **numérico** e `iat`; o `jsonwebtoken` nunca validou
  o tipo de `sub` nem se `iat` está no futuro. O PyJWT >= 2.10 valida ambos por
  padrão, então esses dois checks são desligados explicitamente.
- Tokens novos emitem `sub` como **string** (RFC 7519 §4.1.2). Ninguém lê `sub`
  (a autorização usa `customerId`), então isso é invisível para o sistema.

Endurecimentos em relação ao Node: só HS256 é aceito, `exp` é obrigatório e um
token de acesso precisa carregar `customerId` inteiro — assim o JWT de `state`
do OAuth (que não tem `customerId`) nunca serve como credencial, e vice-versa.
"""

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import jwt

from aurora_common.jsonlog import log_event

ACCESS_ALGORITHM = "HS256"
OAUTH_STATE_PURPOSE = "oauth_state"
OAUTH_STATE_TTL = timedelta(minutes=5)
MIN_RECOMMENDED_SECRET_CHARS = 32


class InvalidTokenError(Exception):
    """Token ausente de requisitos, adulterado, expirado ou do tipo errado."""


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Identidade extraída de um token de acesso válido."""

    customer_id: int
    username: str | None = None
    user_id: int | None = None
    session_id: str | None = None


def parse_bearer_token(authorization_header: str | None) -> str:
    """Extrai o token do cabeçalho `Authorization`, como o Node fazia.

    `header.split(' ')[1]`: o esquema (`Bearer`) não é conferido — a segurança
    vem da assinatura do JWT. Retorna `""` quando não há token.
    """
    parts = (authorization_header or "").split(" ")
    return parts[1] if len(parts) > 1 else ""


def warn_if_secret_is_weak(secret: str) -> None:
    """Impede a subida quando o segredo JWT é ausente, previsível ou curto."""
    normalized = secret.strip().lower()
    placeholders = ("troque", "change_me", "changeme", "replace_me", "your_secret", "example")
    if len(secret) < MIN_RECOMMENDED_SECRET_CHARS or any(p in normalized for p in placeholders):
        log_event(
            "jwt_secret_rejected",
            level="fatal",
            reason="JWT_SECRET precisa ser aleatorio, ter pelo menos 32 caracteres e nao ser um placeholder",
        )
        raise ValueError("JWT_SECRET fraco ou de exemplo; gere um segredo aleatorio com openssl rand -hex 32")


class TokenService:
    """Assina e valida os JWT do sistema (acesso e `state` do OAuth)."""

    def __init__(
        self,
        secret: str,
        access_ttl: timedelta = timedelta(hours=1),
        *,
        now: Callable[[], float] = time.time,
    ) -> None:
        self._secret = secret
        self._access_ttl = access_ttl
        self._now = now

    # ------------------------------------------------------------- emissão
    def issue_access_token(
        self, *, user_id: int, customer_id: int, username: str | None, session_id: str | None = None
    ) -> str:
        claims: dict[str, Any] = {"sub": str(user_id), "customerId": customer_id}
        if username is not None:
            claims["username"] = username
        if session_id is not None:
            claims["sid"] = session_id
        return self._encode(claims, self._access_ttl)

    def issue_state_token(self) -> str:
        """`state` do OAuth: JWT curto e stateless, único a cada chamada (nonce)."""
        claims = {"purpose": OAUTH_STATE_PURPOSE, "nonce": secrets.token_hex(8)}
        return self._encode(claims, OAUTH_STATE_TTL)

    # ---------------------------------------------------------- verificação
    def verify_access_token(self, token: str) -> AuthenticatedUser:
        claims = self._decode(token)
        customer_id = claims.get("customerId")
        if isinstance(customer_id, bool) or not isinstance(customer_id, int):
            raise InvalidTokenError("token sem customerId valido")
        username = claims.get("username")
        session_id = claims.get("sid")
        user_id = None
        if session_id is not None:
            try:
                user_id = int(claims.get("sub"))
            except (TypeError, ValueError):
                raise InvalidTokenError("token sem user id valido") from None
        if session_id is not None and not isinstance(session_id, str):
            raise InvalidTokenError("sessao invalida")
        return AuthenticatedUser(
            customer_id=customer_id,
            username=username if isinstance(username, str) else None,
            user_id=user_id,
            session_id=session_id,
        )

    def verify_state_token(self, token: str | None) -> None:
        if not token:
            raise InvalidTokenError("state ausente")
        if self._decode(token).get("purpose") != OAUTH_STATE_PURPOSE:
            raise InvalidTokenError("token nao e um state de OAuth")

    # ------------------------------------------------------------- internos
    def _encode(self, claims: dict[str, Any], ttl: timedelta) -> str:
        issued_at = int(self._now())
        payload = {**claims, "iat": issued_at, "exp": issued_at + int(ttl.total_seconds())}
        return jwt.encode(payload, self._secret, algorithm=ACCESS_ALGORITHM)

    def _decode(self, token: str) -> dict[str, Any]:
        try:
            return jwt.decode(
                token,
                self._secret,
                algorithms=[ACCESS_ALGORITHM],
                options={"require": ["exp"], "verify_iat": False, "verify_sub": False},
            )
        except jwt.PyJWTError as exc:
            raise InvalidTokenError(str(exc)) from exc
