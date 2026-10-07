"""Cliente HTTP do accounts-api."""

import httpx

from payments_service.ports import UpstreamResponse


class HttpAccountsClient:
    """Implementa `AccountsClient` sobre um `httpx.AsyncClient` já configurado (base_url e prazos)."""

    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def transfer(self, *, authorization: str, dest_identifier: str, amount_cents: int) -> UpstreamResponse:
        response = await self._http.post(
            "/transfers",
            json={"destIdentifier": dest_identifier, "amountCents": amount_cents},
            headers={"Authorization": authorization},
        )
        return UpstreamResponse(status_code=response.status_code, body=response.json())
