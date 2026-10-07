"""Peças puras do OAuth2 com o Google: URL de autorização e verificação do ID token.

A verificação usa PyJWT contra as chaves públicas (JWKS) do Google em vez de
trazer o `google-auth` inteiro: o PyJWT já é dependência (JWT do sistema) e faz
cache das chaves. Checa assinatura RS256, emissor, audiência e validade.
"""

from collections.abc import Callable
from typing import Any
from urllib.parse import quote, urlencode

import jwt

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
OAUTH_SCOPES = ("openid", "email", "profile")
CLOCK_SKEW_SECONDS = 300  # mesma tolerância padrão do google-auth-library

KeyResolver = Callable[[str], Any]


def build_authorization_url(*, client_id: str, redirect_uri: str, state: str) -> str:
    """URL para onde o usuário é redirecionado em `GET /google` (fluxo Authorization Code)."""
    query = urlencode(
        {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": " ".join(OAUTH_SCOPES),
            "state": state,
            "prompt": "select_account",
        },
        quote_via=quote,
    )
    return f"{GOOGLE_AUTH_URL}?{query}"


def jwks_key_resolver(jwks_url: str = GOOGLE_JWKS_URL) -> KeyResolver:
    """Resolve a chave pública que assinou um ID token (JWKS com cache de 1h)."""
    client = jwt.PyJWKClient(jwks_url, cache_jwk_set=True, lifespan=3600)
    return lambda id_token: client.get_signing_key_from_jwt(id_token).key


class GoogleIdTokenVerifier:
    """Valida um ID token do Google. É síncrono (pode buscar o JWKS): rode em thread."""

    def __init__(self, client_id: str, key_resolver: KeyResolver) -> None:
        self._client_id = client_id
        self._resolve_key = key_resolver

    def verify(self, id_token: str) -> dict[str, Any]:
        claims = jwt.decode(
            id_token,
            self._resolve_key(id_token),
            algorithms=["RS256"],
            audience=self._client_id,
            leeway=CLOCK_SKEW_SECONDS,
            options={"require": ["exp", "iat", "sub", "aud", "iss"]},
        )
        if claims["iss"] not in GOOGLE_ISSUERS:
            raise jwt.InvalidIssuerError("emissor do ID token nao e o Google")
        return claims
