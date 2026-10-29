"""Banco em memória com a semântica que importa ao `AccountsService`.

Reproduz: trava por linha (`SELECT ... FOR UPDATE`, liberada no fim da transação),
rollback ao sair de `transaction()` com exceção e injeção de falhas.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any

from accounts_api.models import (
    AccountSummary,
    CreatedTransaction,
    IdempotentTransaction,
    LockedAccount,
    LookupRow,
    ManagedPixKey,
    PixKey,
    PixKeyMaterial,
    Profile,
    ReceiptRow,
    StatementRow,
)

EPOCH = datetime(2026, 9, 1, 12, 0, 0, tzinfo=timezone.utc)
BILLERS = "BILLERS-0"


class Ledger:
    """Estado compartilhado por todas as "conexões" (equivale ao banco)."""

    def __init__(self) -> None:
        self.customers = {
            1: "Cliente Teste Um", 2: "Cliente Teste Dois", 3: "Cliente Teste Tres",
            4: "Cliente Teste Quatro", 6: "Sistema de Pagamentos (Billers)",
        }
        # id -> (customer_id, número, saldo)
        self.accounts: dict[int, dict[str, Any]] = {
            1: {"customer_id": 1, "number": "00001-1", "balance": 500_000, "status": "active"},
            2: {"customer_id": 2, "number": "00002-2", "balance": 250_000, "status": "active"},
            3: {"customer_id": 3, "number": "00003-3", "balance": 100_000, "status": "active"},
            4: {"customer_id": 4, "number": "00004-4", "balance": 75_000, "status": "active"},
            6: {"customer_id": 6, "number": BILLERS, "balance": 0, "status": "active"},
        }
        self.pix_keys = [
            (2, "cpf", "000.000.002-02"), (2, "email", "cliente2@aurora.test"),
            (1, "email", "cliente1@aurora.test"), (1, "random", "aaaa-bbbb"),
        ]
        self.documents = {1: "000.000.001-01", 2: "000.000.002-02", 3: "000.000.003-03", 4: "000.000.004-04"}
        self.verified_emails: dict[int, str] = {}
        self.phones: dict[int, tuple[str | None, bool]] = {}
        self.transactions: list[dict[str, Any]] = []
        self.locks: dict[int, asyncio.Lock] = {}
        self.lock_events: list[tuple[str, int]] = []
        self.fail_on: str | None = None  # nome do método do repositório que deve falhar
        self._ticks = 0

    def lock_for(self, account_id: int) -> asyncio.Lock:
        return self.locks.setdefault(account_id, asyncio.Lock())

    def tick(self) -> datetime:
        self._ticks += 1
        return EPOCH + timedelta(seconds=self._ticks)

    def total_money(self) -> int:
        return sum(account["balance"] for account in self.accounts.values())


class FakeRepository:
    def __init__(self, ledger: Ledger, name: str = "conn") -> None:
        self.ledger = ledger
        self.name = name
        self._held: list[int] = []
        self._in_transaction = False

    # ------------------------------------------------------------------ transação
    @asynccontextmanager
    async def transaction(self):
        snapshot = (
            {i: dict(a) for i, a in self.ledger.accounts.items()},
            list(self.ledger.pix_keys),
            len(self.ledger.transactions),
        )
        self._in_transaction = True
        try:
            yield None
        except BaseException:
            self.ledger.accounts = snapshot[0]  # rollback
            self.ledger.pix_keys = snapshot[1]
            del self.ledger.transactions[snapshot[2]:]
            raise
        finally:
            self._in_transaction = False
            for account_id in self._held:
                self.ledger.lock_for(account_id).release()
            self._held.clear()

    def _maybe_fail(self, method: str) -> None:
        if self.ledger.fail_on == method:
            raise RuntimeError(f"falha injetada em {method}")

    # -------------------------------------------------------------------- leituras
    def _account_row(self, account_id: int) -> AccountSummary:
        account = self.ledger.accounts[account_id]
        return AccountSummary(account_id, account["number"], account["balance"], account["status"])

    async def find_account_by_customer(self, customer_id: int) -> AccountSummary | None:
        self._maybe_fail("find_account_by_customer")
        for account_id, account in sorted(self.ledger.accounts.items()):
            if account["customer_id"] == customer_id:
                return self._account_row(account_id)
        return None

    async def find_profile(self, customer_id: int) -> Profile | None:
        self._maybe_fail("find_profile")
        account = await self.find_account_by_customer(customer_id)
        if account is None or customer_id not in self.ledger.customers:
            return None
        return Profile(customer_id, self.ledger.customers[customer_id], "000.000.00%d-0%d" % (customer_id, customer_id), EPOCH, account)

    async def list_pix_keys(self, account_id: int) -> list[PixKey]:
        return [PixKey(t, v) for a, t, v in sorted(self.ledger.pix_keys, key=lambda k: (k[1], k[2])) if a == account_id]

    async def list_managed_pix_keys(self, account_id: int) -> list[ManagedPixKey]:
        return [
            ManagedPixKey(i, kind, value, EPOCH + timedelta(seconds=i))
            for i, (owner, kind, value) in enumerate(self.ledger.pix_keys, start=1) if owner == account_id
        ]

    async def get_pix_key_material(self, customer_id: int) -> PixKeyMaterial | None:
        if customer_id not in self.ledger.customers:
            return None
        phone_e164, phone_verified = self.ledger.phones.get(customer_id, (None, False))
        return PixKeyMaterial(
            self.ledger.documents.get(customer_id),
            self.ledger.verified_emails.get(customer_id),
            phone_e164,
            phone_verified,
        )

    async def find_pix_key_by_type(self, account_id: int, key_type: str) -> ManagedPixKey | None:
        return next((key for key in await self.list_managed_pix_keys(account_id) if key.type == key_type), None)

    async def insert_managed_pix_key(self, account_id: int, key_type: str, key_value: str) -> ManagedPixKey | None:
        self._maybe_fail("insert_managed_pix_key")
        if any(value == key_value for _, _, value in self.ledger.pix_keys):
            return None
        self.ledger.pix_keys.append((account_id, key_type, key_value))
        key_id = len(self.ledger.pix_keys)
        return ManagedPixKey(key_id, key_type, key_value, EPOCH + timedelta(seconds=key_id))

    async def delete_pix_key(self, account_id: int, key_id: int) -> bool:
        index = key_id - 1
        if index < 0 or index >= len(self.ledger.pix_keys) or self.ledger.pix_keys[index][0] != account_id:
            return False
        self.ledger.pix_keys.pop(index)
        return True

    async def lookup_pix_key(self, identifier: str) -> LookupRow | None:
        from accounts_api.domain import canonical_pix_identifier

        def canonical(value: str) -> str:
            return canonical_pix_identifier(value) or value

        found = next((owner for owner, _, value in self.ledger.pix_keys
                      if value == identifier or canonical(value) == canonical(identifier)), None)
        if found is None:
            return None
        row = self.ledger.accounts[found]
        return LookupRow(row["number"], row["status"], self.ledger.customers.get(row["customer_id"]))

    def _number(self, account_id: int | None) -> str | None:
        return self.ledger.accounts[account_id]["number"] if account_id is not None else None

    def _visible(self, account_id: int, kind: str | None) -> list[dict[str, Any]]:
        rows = [
            t for t in self.ledger.transactions
            if t["source"] == account_id or (t["dest"] == account_id and t["status"] != "failed")
        ]
        if kind:
            rows = [t for t in rows if t["kind"] == kind]
        return sorted(rows, key=lambda t: (t["created_at"], t["id"]), reverse=True)

    async def list_transactions(self, account_id: int, *, kind: str | None, limit: int, offset: int) -> list[StatementRow]:
        self._maybe_fail("list_transactions")
        page = self._visible(account_id, kind)[offset: offset + limit]
        return [
            StatementRow(t["id"], t["kind"], t["status"], t["failure_reason"], t["amount"], t["created_at"],
                         t["source"], self._number(t["source"]), self._number(t["dest"]))
            for t in page
        ]

    async def count_transactions(self, account_id: int, kind: str | None) -> int:
        return len(self._visible(account_id, kind))

    async def find_receipt(self, transaction_id: int, account_id: int) -> ReceiptRow | None:
        for t in self._visible(account_id, None):
            if t["id"] == transaction_id:
                def holder(acc_id: int | None) -> str | None:
                    return self.ledger.customers.get(self.ledger.accounts[acc_id]["customer_id"]) if acc_id else None
                return ReceiptRow(t["id"], t["kind"], t["status"], t["failure_reason"], t["amount"], t["created_at"],
                                  t["source"], self._number(t["source"]), holder(t["source"]),
                                  self._number(t["dest"]), holder(t["dest"]), t.get("biller_name"))
        return None

    async def resolve_account_id(self, identifier: str) -> int | None:
        for account_id, account in self.ledger.accounts.items():
            if account["number"] == identifier:
                return account_id
        for account_id, _, value in self.ledger.pix_keys:
            if value == identifier:
                return account_id
        return None

    async def lookup_account(self, identifier: str) -> LookupRow | None:
        self._maybe_fail("lookup_account")
        account_id = await self.resolve_account_id(identifier)
        if account_id is None:
            return None
        account = self.ledger.accounts[account_id]
        return LookupRow(account["number"], account["status"], self.ledger.customers.get(account["customer_id"]))

    # --------------------------------------------------------------------- escritas
    async def lock_account(self, account_id: int) -> LockedAccount | None:
        assert self._in_transaction, "FOR UPDATE fora de transação não trava nada no Postgres"
        await self.ledger.lock_for(account_id).acquire()
        self._held.append(account_id)
        self.ledger.lock_events.append((self.name, account_id))
        await asyncio.sleep(0)  # cede a vez: força o entrelaçamento entre transferências
        account = self.ledger.accounts.get(account_id)
        return LockedAccount(account_id, account["number"], account["balance"], account["status"], account.get("blocked_balance", 0)) if account else None

    async def find_idempotent_transaction(
        self, source_account_id: int, idempotency_key: str
    ) -> IdempotentTransaction | None:
        self._maybe_fail("find_idempotent_transaction")
        for tx in self.ledger.transactions:
            if tx["source"] == source_account_id and tx.get("idempotency_key") == idempotency_key:
                return IdempotentTransaction(
                    id=tx["id"], dest_account_id=tx["dest"], amount_cents=tx["amount"],
                    status=tx["status"], failure_reason=tx["failure_reason"],
                    biller_name=tx.get("biller_name"), created_at=tx["created_at"],
                )
        return None

    async def debit(self, account_id: int, amount_cents: int) -> None:
        self._maybe_fail("debit")
        self.ledger.accounts[account_id]["balance"] -= amount_cents

    async def credit(self, account_id: int, amount_cents: int) -> None:
        self._maybe_fail("credit")
        self.ledger.accounts[account_id]["balance"] += amount_cents

    async def insert_transaction(self, *, source_account_id: int, dest_account_id: int, amount_cents: int,
                                 kind: str, status: str, failure_reason: str | None = None,
                                 idempotency_key: str | None = None, biller_name: str | None = None) -> CreatedTransaction:
        self._maybe_fail("insert_transaction")
        tx_id = len(self.ledger.transactions) + 1
        created_at = self.ledger.tick()
        self.ledger.transactions.append({
            "id": tx_id, "source": source_account_id, "dest": dest_account_id, "amount": amount_cents,
            "kind": kind, "status": status, "failure_reason": failure_reason, "created_at": created_at,
            "idempotency_key": idempotency_key, "biller_name": biller_name,
        })
        return CreatedTransaction(tx_id, created_at)


class FakeDatabase:
    def __init__(self, ledger: Ledger) -> None:
        self.ledger = ledger
        self._connections = 0

    @asynccontextmanager
    async def repository(self):
        self._connections += 1
        yield FakeRepository(self.ledger, f"conn{self._connections}")


class RecordingMetrics:
    def __init__(self) -> None:
        self.transfers: list[str] = []

    def record_transfer(self, status: str) -> None:
        self.transfers.append(status)
