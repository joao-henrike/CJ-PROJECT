"""Cliente HTTP do OAuth2 do Google: troca o `code` por tokens e valida o ID token."""

import asyncio

import httpx

from auth_service.google_oauth import GOOGLE_TOKEN_URL, GoogleIdTokenVerifier, build_authorization_url
from auth_service.models import GoogleProfile

VERIFY_TIMEOUT_SECONDS = 15.0


class GoogleOAuthClient:
    """Implementa `GoogleIdentityProvider`."""

    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        callback_url: str,
        http: httpx.AsyncClient,
        verifier: GoogleIdTokenVerifier,
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._callback_url = callback_url
        self._http = http
        self._verifier = verifier

    def authorization_url(self, state: str) -> str:
        return build_authorization_url(client_id=self._client_id, redirect_uri=self._callback_url, state=state)

    async def fetch_profile(self, code: str) -> GoogleProfile:
        response = await self._http.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "redirect_uri": self._callback_url,
                "grant_type": "authorization_code",
            },
        )
        response.raise_for_status()
        id_token = response.json().get("id_token")
        if not id_token:
            raise ValueError("resposta do Google sem id_token")

        # Verificar pode buscar o JWKS pela rede (bloqueante): fora do loop de eventos.
        claims = await asyncio.wait_for(
            asyncio.to_thread(self._verifier.verify, id_token), timeout=VERIFY_TIMEOUT_SECONDS
        )
        return GoogleProfile(
            sub=str(claims["sub"]),
            email=claims.get("email"),
            name=claims.get("name"),
            email_verified=claims.get("email_verified") is True,
        )
