from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class UpstreamResponse:
    """Resposta do accounts-api: status HTTP e corpo JSON já decodificado."""

    status_code: int
    body: Any

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300


class AccountsClient(Protocol):
    async def transfer(
        self, *, authorization: str, dest_identifier: str, amount_cents: int,
        idempotency_key: str | None = None, biller_name: str | None = None,
        transaction_totp: str | None = None,
    ) -> UpstreamResponse:
        """POST /transfers repassando o `Authorization` do cliente sem alteração.

        Levanta exceção se o accounts-api estiver inacessível, estourar o prazo
        ou responder algo que não seja JSON.
        """


class PaymentMetrics(Protocol):
    def payment(self, status: str) -> None:
        """`status`: "success" | "failed" (rótulo de `bank_payments_total`)."""
