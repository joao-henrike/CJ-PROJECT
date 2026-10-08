"""Cliente HTTP do accounts-api."""

import httpx

from payments_service.ports import UpstreamResponse


class HttpAccountsClient:
    """Implementa `AccountsClient` sobre um `httpx.AsyncClient` já configurado (base_url e prazos)."""

    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def transfer(
        self,
        *,
        authorization: str,
        dest_identifier: str,
        amount_cents: int,
        idempotency_key: str,
        idempotency_context: str,
    ) -> UpstreamResponse:
        response = await self._http.post(
            "/transfers",
            json={"destIdentifier": dest_identifier, "amountCents": amount_cents},
            headers={
                "Authorization": authorization,
                "Idempotency-Key": idempotency_key,
                "X-Aurora-Idempotency-Scope": "payment",
                "X-Aurora-Idempotency-Context": idempotency_context,
            },
        )
        return UpstreamResponse(status_code=response.status_code, body=response.json())
