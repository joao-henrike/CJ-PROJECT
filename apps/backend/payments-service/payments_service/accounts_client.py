"""Cliente HTTP do accounts-api."""

import httpx

from payments_service.ports import UpstreamResponse


class HttpAccountsClient:
    """Implementa `AccountsClient` sobre um `httpx.AsyncClient` já configurado (base_url e prazos)."""

    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def transfer(self, *, authorization: str, dest_identifier: str, amount_cents: int, idempotency_key: str | None = None, biller_name: str | None = None) -> UpstreamResponse:
        headers = {"Authorization": authorization}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        payload = {"destIdentifier": dest_identifier, "amountCents": amount_cents}
        if biller_name:
            payload["billerName"] = biller_name
        response = await self._http.post("/transfers", json=payload, headers=headers)
        return UpstreamResponse(status_code=response.status_code, body=response.json())
