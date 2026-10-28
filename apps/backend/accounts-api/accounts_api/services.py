"""Casos de uso do accounts-api: onde vivem as regras de negócio.

Toda leitura/escrita acontece sobre a conta do titular autenticado (derivada do
JWT), nunca sobre um id informado pelo cliente — isso elimina IDOR por desenho.
"""

from aurora_common.errors import INTERNAL_ERROR_MESSAGE, AppError, error_message, internal_errors
from aurora_common.jsonlog import log_event

from accounts_api.domain import display_holder, kind_for
from accounts_api.models import (
    AccountSummary,
    CreatedTransaction,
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


class AccountsService:
    def __init__(
        self, db: AccountsDatabase, metrics: TransferMetrics, *, billers_account_number: str
    ) -> None:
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

    async def get_statement(
        self, customer_id: int, *, limit: int, offset: int, kind: str | None
    ) -> Statement:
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
            biller_name=row.biller_name,
        )

    # --------------------------------------------------------------- transferência
    def reject_invalid_payload(self, customer_id: int) -> AppError:
        """Registra a tentativa com payload inválido e devolve o erro 400 a ser lançado."""
        self._metrics.record_transfer("failed")
        log_event("transfer_attempt", customerId=customer_id, result="failed", reason="payload_invalido")
        return AppError(
            400, "destIdentifier e amountCents (inteiro positivo, em centavos) sao obrigatorios"
        )

    async def transfer(self, customer_id: int, command: TransferCommand) -> TransferReceipt:
        """Transferência atômica entre a conta do titular e o destino (conta ou chave Pix)."""
        try:
            return await self._execute_transfer(customer_id, command)
        except AppError:
            raise
        except Exception as exc:
            self._metrics.record_transfer("failed")
            log_event("transfer_error", level="error", customerId=customer_id, error=error_message(exc))
            raise AppError(500, INTERNAL_ERROR_MESSAGE) from exc

    async def _execute_transfer(self, customer_id: int, command: TransferCommand) -> TransferReceipt:
        created: CreatedTransaction | None = None

        async with self._db.repository() as repo:
            # Resolução sem trava: só o que for efetivamente usado é travado abaixo.
            source = await repo.find_account_by_customer(customer_id)
            dest_id = await repo.resolve_account_id(command.dest_identifier)
            if source is None or dest_id is None:
                raise self._account_not_found(customer_id, command)
            if source.id == dest_id:
                self._metrics.record_transfer("failed")
                raise AppError(400, "conta de origem e destino nao podem ser iguais")

            async with repo.transaction():
                locked = await self._lock_both(repo, source.id, dest_id)
                if locked is None:
                    raise self._account_not_found(customer_id, command)
                locked_source, locked_dest = locked
                kind = kind_for(locked_dest.account_number, billers_account_number=self._billers)

                # A mesma chave do mesmo titular nunca executa a operação duas vezes.
                if command.idempotency_key:
                    previous = await repo.find_idempotent_transaction(locked_source.id, command.idempotency_key)
                    if previous is not None:
                        same_request = (
                            previous.dest_account_id == locked_dest.id
                            and previous.amount_cents == command.amount_cents
                            and previous.biller_name == (command.biller_name if kind == "payment" else None)
                        )
                        if not same_request:
                            self._metrics.record_transfer("failed")
                            raise AppError(409, "Idempotency-Key reutilizada com dados diferentes")
                        if previous.status == "failed":
                            self._metrics.record_transfer("failed")
                            message = "saldo insuficiente" if previous.failure_reason == INSUFFICIENT_FUNDS_REASON else "operacao recusada"
                            raise AppError(422, message)
                        return TransferReceipt(
                            transaction_id=previous.id,
                            amount_cents=previous.amount_cents,
                            created_at=previous.created_at,
                        )

                if locked_source.status != "active":
                    self._metrics.record_transfer("failed")
                    raise AppError(403, "conta de origem bloqueada")
                if locked_dest.status != "active":
                    self._metrics.record_transfer("failed")
                    raise AppError(409, "conta destinataria indisponivel")

                # O saldo só vale porque foi lido DEPOIS da trava da linha.
                if locked_source.balance_cents - locked_source.blocked_balance_cents < command.amount_cents:
                    await repo.insert_transaction(
                        source_account_id=locked_source.id,
                        dest_account_id=locked_dest.id,
                        amount_cents=command.amount_cents,
                        kind=kind,
                        status="failed",
                        failure_reason=INSUFFICIENT_FUNDS_REASON,
                        idempotency_key=command.idempotency_key,
                        biller_name=command.biller_name if kind == "payment" else None,
                    )
                else:
                    await repo.debit(locked_source.id, command.amount_cents)
                    await repo.credit(locked_dest.id, command.amount_cents)
                    created = await repo.insert_transaction(
                        source_account_id=locked_source.id,
                        dest_account_id=locked_dest.id,
                        amount_cents=command.amount_cents,
                        kind=kind,
                        status="success",
                        idempotency_key=command.idempotency_key,
                        biller_name=command.biller_name if kind == "payment" else None,
                    )

        # Daqui para baixo a transação já foi confirmada (COMMIT).
        if created is None:
            self._metrics.record_transfer("failed")
            log_event(
                "transfer_attempt",
                level="warn",
                customerId=customer_id,
                sourceAccountId=source.id,
                amountCents=command.amount_cents,
                result="failed",
                reason=INSUFFICIENT_FUNDS_REASON,
            )
            raise AppError(422, "saldo insuficiente")

        self._metrics.record_transfer("success")
        log_event(
            "transfer_attempt",
            customerId=customer_id,
            sourceAccountId=source.id,
            destAccountId=dest_id,
            amountCents=command.amount_cents,
            result="success",
            transactionId=created.id,
        )
        return TransferReceipt(
            transaction_id=created.id, amount_cents=command.amount_cents, created_at=created.created_at
        )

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
