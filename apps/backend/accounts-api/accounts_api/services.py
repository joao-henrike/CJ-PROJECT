"""Casos de uso do accounts-api: onde vivem as regras de negócio.

Toda leitura/escrita acontece sobre a conta do titular autenticado (derivada do
JWT), nunca sobre um id informado pelo cliente — isso elimina IDOR por desenho.
"""
from dataclasses import dataclass
from datetime import datetime

from aurora_common.errors import INTERNAL_ERROR_MESSAGE, AppError, error_message, internal_errors
from aurora_common.idempotency import request_fingerprint
from aurora_common.jsonlog import log_event

from accounts_api.domain import display_holder, kind_for
from accounts_api.models import (
    AccountSummary,
    CreatedTransaction,
    IdempotencyRecord,
    LockedAccount,
    LookupView,
    Party,
    ProfileView,
    ReceiptView,
    Statement,
    StatementItem,
    StatementRow,
    TransferReceipt,
)
from accounts_api.payloads import TransferCommand
from accounts_api.ports import AccountsDatabase, AccountsRepository, TransferMetrics

ACCOUNT_NOT_FOUND = "conta nao encontrada"
INSUFFICIENT_FUNDS_REASON = "saldo_insuficiente"
ACCOUNT_UNAVAILABLE_REASON = "conta_indisponivel"
ACCOUNT_UNAVAILABLE_MESSAGE = "conta indisponivel para movimentacao"


@dataclass(frozen=True, slots=True)
class _TransferExecution:
    result: TransferReceipt | AppError
    replayed: bool
    failure_reason: str | None = None
    failure_role: str | None = None
    failure_status: str | None = None
    source_account_id: int | None = None
    dest_account_id: int | None = None


class AccountsService:
    def __init__(self, db: AccountsDatabase, metrics: TransferMetrics, *, billers_account_number: str) -> None:
        self._db = db
        self._metrics = metrics
        self._billers = billers_account_number

    # ------------------------------------------------------------------ consultas
    async def get_balance(self, customer_id: int) -> AccountSummary:
        with internal_errors("balance_query_error"):
            async with self._db.repository() as repo:
                account = await repo.find_account_by_customer(customer_id)
        if account is None:
            raise AppError(404, ACCOUNT_NOT_FOUND)
        return account

    async def get_profile(self, customer_id: int) -> ProfileView:
        with internal_errors("profile_query_error"):
            async with self._db.repository() as repo:
                profile = await repo.find_profile(customer_id)
                if profile is None:
                    raise AppError(404, "titular nao encontrado")
                pix_keys = await repo.list_pix_keys(profile.account.id)
        return ProfileView(profile=profile, pix_keys=pix_keys)

    async def get_statement(self, customer_id: int, *, limit: int, offset: int, kind: str | None) -> Statement:
        with internal_errors("transactions_query_error"):
            async with self._db.repository() as repo:
                account = await repo.find_account_by_customer(customer_id)
                if account is None:
                    raise AppError(404, ACCOUNT_NOT_FOUND)
                rows = await repo.list_transactions(account.id, kind=kind, limit=limit, offset=offset)
                total = await repo.count_transactions(account.id, kind)
        items = [self._statement_item(row, account.id) for row in rows]
        return Statement(total=total, limit=limit, offset=offset, items=items)

    async def lookup(self, identifier: str) -> LookupView:
        """Confirmação de destinatário: nome mascarado para número de conta OU chave Pix."""
        with internal_errors("lookup_error"):
            async with self._db.repository() as repo:
                row = await repo.lookup_account(identifier)
        if row is None:
            raise AppError(404, ACCOUNT_NOT_FOUND)
        return LookupView(
            account_number=row.account_number,
            holder_name=self._holder(row.account_number, row.full_name),
            status=row.status,
        )

    async def get_receipt(self, customer_id: int, transaction_id: int) -> ReceiptView:
        with internal_errors("transaction_detail_error"):
            async with self._db.repository() as repo:
                account = await repo.find_account_by_customer(customer_id)
                if account is None:
                    raise AppError(404, ACCOUNT_NOT_FOUND)
                row = await repo.find_receipt(transaction_id, account.id)
        if row is None:
            # 404 (e não 403) de propósito: não revela que a transação existe
            # e pertence a outra pessoa.
            raise AppError(404, "transacao nao encontrada")
        return ReceiptView(
            id=row.id,
            direction="out" if row.source_account_id == account.id else "in",
            kind=row.kind,
            status=row.status,
            failure_reason=row.failure_reason,
            amount_cents=row.amount_cents,
            created_at=row.created_at,
            sender=Party(row.source_number, self._holder(row.source_number, row.source_name)),
            recipient=Party(row.dest_number, self._holder(row.dest_number, row.dest_name)),
        )

    # --------------------------------------------------------------- transferência
    def reject_invalid_payload(self, customer_id: int) -> AppError:
        """Registra a tentativa com payload inválido e devolve o erro 400 a ser lançado."""
        self._metrics.record_transfer("failed")
        log_event("transfer_attempt", customerId=customer_id, result="failed", reason="payload_invalido")
        return AppError(400, "destIdentifier e amountCents (inteiro positivo, em centavos) sao obrigatorios")

    async def transfer(
        self,
        customer_id: int,
        command: TransferCommand,
        *,
        idempotency_key: str,
        idempotency_scope: str = "transfer",
        idempotency_context: str = "",
    ) -> TransferReceipt:
        """Executa uma operação financeira com replay seguro por Idempotency-Key."""
        try:
            execution = await self._execute_transfer(
                customer_id,
                command,
                idempotency_key=idempotency_key,
                idempotency_scope=idempotency_scope,
                idempotency_context=idempotency_context,
            )
            if execution.replayed:
                if isinstance(execution.result, AppError):
                    raise execution.result
                return execution.result

            if isinstance(execution.result, AppError):
                self._metrics.record_transfer("failed")
                if execution.failure_reason == ACCOUNT_UNAVAILABLE_REASON:
                    log_event(
                        "transfer_attempt",
                        level="warn",
                        customerId=customer_id,
                        sourceAccountId=execution.source_account_id,
                        destAccountId=execution.dest_account_id,
                        amountCents=command.amount_cents,
                        result="failed",
                        reason=ACCOUNT_UNAVAILABLE_REASON,
                        accountRole=execution.failure_role,
                        accountStatus=execution.failure_status,
                    )
                elif execution.failure_reason == INSUFFICIENT_FUNDS_REASON:
                    log_event(
                        "transfer_attempt",
                        level="warn",
                        customerId=customer_id,
                        sourceAccountId=execution.source_account_id,
                        destIdentifier=command.dest_identifier,
                        amountCents=command.amount_cents,
                        result="failed",
                        reason=INSUFFICIENT_FUNDS_REASON,
                    )
                raise execution.result

            self._metrics.record_transfer("success")
            log_event(
                "transfer_attempt",
                customerId=customer_id,
                sourceAccountId=execution.source_account_id,
                destAccountId=execution.dest_account_id,
                amountCents=command.amount_cents,
                result="success",
                transactionId=execution.result.transaction_id,
            )
            return execution.result
        except AppError:
            raise
        except Exception as exc:
            self._metrics.record_transfer("failed")
            log_event("transfer_error", level="error", customerId=customer_id, error=error_message(exc))
            raise AppError(500, INTERNAL_ERROR_MESSAGE) from exc

    async def _execute_transfer(
        self,
        customer_id: int,
        command: TransferCommand,
        *,
        idempotency_key: str,
        idempotency_scope: str,
        idempotency_context: str,
    ) -> "_TransferExecution":
        if idempotency_scope not in {"transfer", "payment"}:
            raise AppError(400, "escopo de idempotencia invalido")

        async with self._db.repository() as repo:
            source = await repo.find_account_by_customer(customer_id)
            dest_id = await repo.resolve_account_id(command.dest_identifier)
            if source is None or dest_id is None:
                raise self._account_not_found(customer_id, command)
            if source.id == dest_id:
                self._metrics.record_transfer("failed")
                raise AppError(400, "conta de origem e destino nao podem ser iguais")

            request_hash = request_fingerprint(
                scope=idempotency_scope,
                payload={"destIdentifier": command.dest_identifier, "amountCents": command.amount_cents},
                context=idempotency_context,
            )

            async with repo.transaction():
                record = await repo.claim_idempotency(
                    customer_id=customer_id,
                    scope=idempotency_scope,
                    key_value=idempotency_key,
                    request_hash=request_hash,
                )
                if record.request_hash != request_hash:
                    raise AppError(422, "Idempotency-Key ja utilizada com outra operacao")

                if record.response_status is not None:
                    return _TransferExecution(self._replay_idempotency(record), True)

                locked = await self._lock_both(repo, source.id, dest_id)
                if locked is None:
                    raise self._account_not_found(customer_id, command)
                locked_source, locked_dest = locked

                if locked_source.status != "active" or locked_dest.status != "active":
                    error = AppError(409, ACCOUNT_UNAVAILABLE_MESSAGE)
                    await repo.complete_idempotency(
                        record.id,
                        response_status=error.status_code,
                        response_body={"error": error.message},
                    )
                    blocked_is_source = locked_source.status != "active"
                    return _TransferExecution(
                        result=error,
                        replayed=False,
                        failure_reason=ACCOUNT_UNAVAILABLE_REASON,
                        failure_role="origem" if blocked_is_source else "destino",
                        failure_status=locked_source.status if blocked_is_source else locked_dest.status,
                        source_account_id=locked_source.id,
                        dest_account_id=locked_dest.id,
                    )

                kind = kind_for(locked_dest.account_number, billers_account_number=self._billers)

                if locked_source.balance_cents < command.amount_cents:
                    await repo.insert_transaction(
                        source_account_id=locked_source.id,
                        dest_account_id=locked_dest.id,
                        amount_cents=command.amount_cents,
                        kind=kind,
                        status="failed",
                        failure_reason=INSUFFICIENT_FUNDS_REASON,
                    )
                    error = AppError(422, "saldo insuficiente")
                    await repo.complete_idempotency(
                        record.id,
                        response_status=error.status_code,
                        response_body={"error": error.message},
                    )
                    return _TransferExecution(
                        result=error,
                        replayed=False,
                        failure_reason=INSUFFICIENT_FUNDS_REASON,
                        source_account_id=locked_source.id,
                        dest_account_id=locked_dest.id,
                    )

                await repo.debit(locked_source.id, command.amount_cents)
                await repo.credit(locked_dest.id, command.amount_cents)
                created = await repo.insert_transaction(
                    source_account_id=locked_source.id,
                    dest_account_id=locked_dest.id,
                    amount_cents=command.amount_cents,
                    kind=kind,
                    status="success",
                )
                receipt = TransferReceipt(
                    transaction_id=created.id,
                    amount_cents=command.amount_cents,
                    created_at=created.created_at,
                )
                await repo.complete_idempotency(
                    record.id,
                    response_status=201,
                    response_body={
                        "transactionId": receipt.transaction_id,
                        "status": "success",
                        "amountCents": receipt.amount_cents,
                        "createdAt": self._created_at_for_idempotency(receipt.created_at),
                    },
                )
                return _TransferExecution(
                    result=receipt,
                    replayed=False,
                    source_account_id=locked_source.id,
                    dest_account_id=locked_dest.id,
                )

    @staticmethod
    def _created_at_for_idempotency(created_at: datetime) -> str:
        return created_at.isoformat(timespec="milliseconds").replace("+00:00", "Z")

    @staticmethod
    def _replay_idempotency(record: IdempotencyRecord) -> TransferReceipt | AppError:
        if record.response_status is None or not isinstance(record.response_body, dict):
            raise RuntimeError("registro de idempotencia sem resultado concluido")
        if record.response_status != 201:
            message = record.response_body.get("error")
            if not isinstance(message, str):
                raise RuntimeError("registro de idempotencia com erro invalido")
            return AppError(record.response_status, message)
        try:
            transaction_id = int(record.response_body["transactionId"])
            amount_cents = int(record.response_body["amountCents"])
            created_at = datetime.fromisoformat(str(record.response_body["createdAt"]).replace("Z", "+00:00"))
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeError("registro de idempotencia com resposta invalida") from exc
        return TransferReceipt(transaction_id=transaction_id, amount_cents=amount_cents, created_at=created_at)

    @staticmethod
    async def _lock_both(
        repo: AccountsRepository, source_id: int, dest_id: int
    ) -> tuple[LockedAccount, LockedAccount] | None:
        """Trava as duas contas SEMPRE em ordem crescente de id.

        O Node travava origem e depois destino; duas transferências cruzadas
        (A->B e B->A) podiam esperar uma pela outra (deadlock) e uma delas
        falhava com 500. Com ordem global única isso não acontece.
        """
        locked: dict[int, LockedAccount] = {}
        for account_id in sorted({source_id, dest_id}):
            account = await repo.lock_account(account_id)
            if account is None:
                return None
            locked[account_id] = account
        return locked[source_id], locked[dest_id]

    def _account_not_found(self, customer_id: int, command: TransferCommand) -> AppError:
        self._metrics.record_transfer("failed")
        log_event(
            "transfer_attempt",
            customerId=customer_id,
            destIdentifier=command.dest_identifier,
            amountCents=command.amount_cents,
            result="failed",
            reason="conta_nao_encontrada",
        )
        return AppError(404, "conta de origem ou destino nao encontrada")

    # ------------------------------------------------------------------- auxiliares
    def _holder(self, account_number: str | None, full_name: str | None) -> str:
        return display_holder(account_number, full_name, billers_account_number=self._billers)

    @staticmethod
    def _statement_item(row: StatementRow, account_id: int) -> StatementItem:
        outgoing = row.source_account_id == account_id
        return StatementItem(
            id=row.id,
            direction="out" if outgoing else "in",
            kind=row.kind,
            status=row.status,
            failure_reason=row.failure_reason,
            amount_cents=row.amount_cents,
            counterparty=row.dest_number if outgoing else row.source_number,
            created_at=row.created_at,
        )
