"""Contratos (Protocols) que o serviço exige: permitem trocar o Postgres por um fake nos testes."""

from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol

from accounts_api.models import (
    AccountSummary,
    CreatedTransaction,
    LockedAccount,
    IdempotentTransaction,
    LookupRow,
    ManagedPixKey,
    PixKey,
    PixKeyMaterial,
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
    async def list_managed_pix_keys(self, account_id: int) -> list[ManagedPixKey]: ...
    async def get_pix_key_material(self, customer_id: int) -> PixKeyMaterial | None: ...
    async def find_pix_key_by_type(self, account_id: int, key_type: str) -> ManagedPixKey | None: ...
    async def insert_managed_pix_key(self, account_id: int, key_type: str, key_value: str) -> ManagedPixKey | None: ...
    async def delete_pix_key(self, account_id: int, key_id: int) -> bool: ...
    async def lookup_pix_key(self, identifier: str) -> LookupRow | None: ...
    async def list_transactions(
        self, account_id: int, *, kind: str | None, limit: int, offset: int
    ) -> list[StatementRow]: ...
    async def count_transactions(self, account_id: int, kind: str | None) -> int: ...
    async def find_receipt(self, transaction_id: int, account_id: int) -> ReceiptRow | None: ...
    async def lookup_account(self, identifier: str) -> LookupRow | None: ...
    async def resolve_account_id(self, identifier: str) -> int | None: ...
    async def lock_account(self, account_id: int) -> LockedAccount | None: ...
    async def find_idempotent_transaction(
        self, source_account_id: int, idempotency_key: str
    ) -> IdempotentTransaction | None: ...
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
        idempotency_key: str | None = None,
        biller_name: str | None = None,
    ) -> CreatedTransaction: ...


class AccountsDatabase(Protocol):
    """Fornece um repositório com uma conexão exclusiva pelo tempo do bloco `async with`."""

    def repository(self) -> AbstractAsyncContextManager[AccountsRepository]: ...


class TransferMetrics(Protocol):
    def record_transfer(self, status: str) -> None:
        """`status`: "success" | "failed" (rótulo de `bank_transfers_total`)."""
