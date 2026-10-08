"""Contratos (Protocols) que o serviço exige: permitem trocar o Postgres por um fake nos testes."""

from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol

from accounts_api.models import (
    AccountSummary,
    CreatedTransaction,
    IdempotencyRecord,
    LockedAccount,
    LookupRow,
    PixKey,
    Profile,
    ReceiptRow,
    StatementRow,
)


class AccountsRepository(Protocol):
    """Operações SQL sobre contas, transações e chaves Pix, numa única conexão."""

    def transaction(self) -> AbstractAsyncContextManager[Any]: ...

    async def find_account_by_customer(self, customer_id: int) -> AccountSummary | None: ...
    async def find_profile(self, customer_id: int) -> Profile | None: ...
    async def list_pix_keys(self, account_id: int) -> list[PixKey]: ...
    async def list_transactions(
        self, account_id: int, *, kind: str | None, limit: int, offset: int
    ) -> list[StatementRow]: ...
    async def count_transactions(self, account_id: int, kind: str | None) -> int: ...
    async def find_receipt(self, transaction_id: int, account_id: int) -> ReceiptRow | None: ...
    async def lookup_account(self, identifier: str) -> LookupRow | None: ...
    async def resolve_account_id(self, identifier: str) -> int | None: ...
    async def claim_idempotency(
        self,
        *,
        customer_id: int,
        scope: str,
        key_value: str,
        request_hash: str,
    ) -> IdempotencyRecord: ...
    async def complete_idempotency(
        self,
        record_id: int,
        *,
        response_status: int,
        response_body: dict[str, Any],
    ) -> None: ...
    async def lock_account(self, account_id: int) -> LockedAccount | None: ...
    async def debit(self, account_id: int, amount_cents: int) -> None: ...
    async def credit(self, account_id: int, amount_cents: int) -> None: ...
    async def insert_transaction(
        self,
        *,
        source_account_id: int,
        dest_account_id: int,
        amount_cents: int,
        kind: str,
        status: str,
        failure_reason: str | None = None,
    ) -> CreatedTransaction: ...


class AccountsDatabase(Protocol):
    """Fornece um repositório com uma conexão exclusiva pelo tempo do bloco `async with`."""

    def repository(self) -> AbstractAsyncContextManager[AccountsRepository]: ...


class TransferMetrics(Protocol):
    def record_transfer(self, status: str) -> None:
        """`status`: "success" | "failed" (rótulo de `bank_transfers_total`)."""
