"""Caso de uso do payments-service.

O pagamento reaproveita o ledger do accounts-api: internamente é uma transferência
da conta do cliente autenticado para a conta de sistema de billers. O JWT do
cliente é repassado sem alteração — quem valida e aplica a autorização continua
sendo o accounts-api (por isso este serviço não conhece o segredo do JWT).
"""

from typing import Any

from aurora_common.errors import AppError, error_message
from aurora_common.idempotency import IDEMPOTENCY_KEY_REQUIRED_MESSAGE
from aurora_common.idempotency import context_digest
from aurora_common.jsonlog import log_event

from payments_service.payloads import PaymentCommand
from payments_service.ports import AccountsClient, PaymentMetrics

INVALID_PAYLOAD_MESSAGE = "billerName e amountCents (inteiro positivo, em centavos) sao obrigatorios"
UPSTREAM_UNAVAILABLE_MESSAGE = "accounts-api indisponivel"
DEFAULT_FAILURE_MESSAGE = "falha ao processar pagamento"


class PaymentService:
    def __init__(self, accounts: AccountsClient, metrics: PaymentMetrics, *, billers_account_number: str) -> None:
        self._accounts = accounts
        self._metrics = metrics
        self._billers = billers_account_number

    async def create(
        self,
        authorization: str | None,
        command: PaymentCommand | None,
        *,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Devolve o corpo do 201 e repassa a identidade da operação ao ledger."""
        if not authorization:
            self._metrics.payment("failed")
            raise AppError(401, "token ausente")
        if not idempotency_key:
            self._metrics.payment("failed")
            raise AppError(400, IDEMPOTENCY_KEY_REQUIRED_MESSAGE)
        if command is None:
            self._metrics.payment("failed")
            log_event("payment_attempt", result="failed", reason="payload_invalido")
            raise AppError(400, INVALID_PAYLOAD_MESSAGE)

        try:
            upstream = await self._accounts.transfer(
                authorization=authorization,
                dest_identifier=self._billers,
                amount_cents=command.amount_cents,
                idempotency_key=idempotency_key,
                idempotency_context=context_digest(command.biller_name),
            )
        except Exception as exc:
            self._metrics.payment("failed")
            log_event(
                "payment_error",
                level="error",
                billerName=command.biller_name,
                amountCents=command.amount_cents,
                error=error_message(exc),
            )
            raise AppError(502, UPSTREAM_UNAVAILABLE_MESSAGE) from exc

        body = upstream.body if isinstance(upstream.body, dict) else {}
        if not upstream.ok:
            reason = body.get("error")
            self._metrics.payment("failed")
            log_event(
                "payment_attempt",
                level="warn",
                billerName=command.biller_name,
                amountCents=command.amount_cents,
                result="failed",
                reason=reason,
            )
            # Mantém o status do accounts-api (401, 404, 422...) e a mensagem dele.
            raise AppError(upstream.status_code, reason or DEFAULT_FAILURE_MESSAGE)

        self._metrics.payment("success")
        log_event(
            "payment_attempt",
            billerName=command.biller_name,
            amountCents=command.amount_cents,
            result="success",
            transactionId=body.get("transactionId"),
        )
        return {**body, "billerName": command.biller_name}
