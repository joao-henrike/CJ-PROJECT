"""Acesso ao MariaDB: SQL puro e sempre parametrizado (nenhum dado do cliente entra no texto da query)."""

from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

from asyncmy.errors import IntegrityError

from accounts_api.domain import canonical_pix_identifier
from accounts_api.models import (
    AccountSummary,
    CreatedTransaction,
    IdempotentTransaction,
    LockedAccount,
    LookupRow,
    ManagedPixKey,
    PixKey,
    PixKeyMaterial,
    PaymentCard,
    Profile,
    ReceiptRow,
    StatementRow,
)

Params = Mapping[str, Any] | Sequence[Any]

# Fragmentos CONSTANTES escolhidos pelo código (nunca montados a partir da entrada do cliente).
_KIND_FILTER = "AND t.kind = %(kind)s"

_ACCOUNT_BY_CUSTOMER_SQL = """
SELECT id, account_number, balance_cents, status
  FROM accounts
 WHERE customer_id = %s
 ORDER BY id
 LIMIT 1
"""

_LOCK_ACCOUNT_SQL = """
SELECT id, account_number, balance_cents, blocked_balance_cents, status
  FROM accounts
 WHERE id = %s
   FOR UPDATE
"""

_PROFILE_SQL = """
SELECT c.id AS customer_id, c.full_name, c.document_id, c.created_at AS customer_since,
       a.id AS account_id, a.account_number, a.balance_cents, a.status
  FROM customers c
  JOIN accounts a ON a.customer_id = c.id
 WHERE c.id = %s
 ORDER BY a.id
 LIMIT 1
"""

_STATEMENT_SQL = """
SELECT t.id, t.amount_cents, t.kind, t.status, t.failure_reason, t.created_at,
       t.source_account_id,
       src.account_number AS source_number,
       dst.account_number AS dest_number
  FROM transactions t
  LEFT JOIN accounts src ON src.id = t.source_account_id
  LEFT JOIN accounts dst ON dst.id = t.dest_account_id
 WHERE (t.source_account_id = %(account_id)s OR (t.dest_account_id = %(account_id)s AND t.status <> 'failed')) {kind_filter}
 ORDER BY t.created_at DESC, t.id DESC
 LIMIT %(limit)s OFFSET %(offset)s
"""

_COUNT_SQL = """
SELECT COUNT(*) AS total
  FROM transactions t
 WHERE (t.source_account_id = %(account_id)s OR (t.dest_account_id = %(account_id)s AND t.status <> 'failed')) {kind_filter}
"""

_RECEIPT_SQL = """
SELECT t.id, t.kind, t.status, t.failure_reason, t.amount_cents, t.created_at,
       t.biller_name, t.source_account_id,
       src.account_number AS source_number, srcc.full_name AS source_name,
       dst.account_number AS dest_number,   dstc.full_name AS dest_name
  FROM transactions t
  LEFT JOIN accounts src   ON src.id   = t.source_account_id
  LEFT JOIN accounts dst   ON dst.id   = t.dest_account_id
  LEFT JOIN customers srcc ON srcc.id  = src.customer_id
  LEFT JOIN customers dstc ON dstc.id  = dst.customer_id
 WHERE t.id = %(transaction_id)s
   AND (t.source_account_id = %(account_id)s OR (t.dest_account_id = %(account_id)s AND t.status <> 'failed'))
"""

# Número de conta tem prioridade sobre chave Pix (mesma ordem usada ao transferir).
_LOOKUP_SQL = """
(SELECT a.account_number, a.status, c.full_name, 0 AS priority
   FROM accounts a
   LEFT JOIN customers c ON c.id = a.customer_id
  WHERE a.account_number = %(identifier)s)
UNION ALL
(SELECT a.account_number, a.status, c.full_name, 1 AS priority
   FROM pix_keys k
   JOIN accounts a ON a.id = k.account_id
   LEFT JOIN customers c ON c.id = a.customer_id
  WHERE k.key_value = %(identifier)s)
ORDER BY priority
LIMIT 1
"""

_PIX_KEY_LOOKUP_SQL = """
SELECT a.account_number, a.status, c.full_name
  FROM pix_keys k
  JOIN accounts a ON a.id = k.account_id
  LEFT JOIN customers c ON c.id = a.customer_id
 WHERE k.key_value = %(identifier)s
 LIMIT 1
"""


class MariaDBAccountsRepository:
    """Implementa `AccountsRepository` sobre uma conexão MariaDB exclusiva."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn

    def transaction(self) -> AbstractAsyncContextManager[Any]:
        return self._conn.transaction()

    # ------------------------------------------------------------------ leituras
    async def find_account_by_customer(self, customer_id: int) -> AccountSummary | None:
        row = await self._one(_ACCOUNT_BY_CUSTOMER_SQL, (customer_id,))
        return AccountSummary(**row) if row else None

    async def find_profile(self, customer_id: int) -> Profile | None:
        row = await self._one(_PROFILE_SQL, (customer_id,))
        if row is None:
            return None
        return Profile(
            customer_id=row["customer_id"],
            full_name=row["full_name"],
            document_id=row["document_id"],
            customer_since=row["customer_since"],
            account=AccountSummary(
                id=row["account_id"],
                account_number=row["account_number"],
                balance_cents=row["balance_cents"],
                status=row["status"],
            ),
        )

    async def list_pix_keys(self, account_id: int) -> list[PixKey]:
        rows = await self._all(
            "SELECT key_type, key_value FROM pix_keys WHERE account_id = %s ORDER BY key_type, key_value",
            (account_id,),
        )
        return [PixKey(type=row["key_type"], value=row["key_value"]) for row in rows]

    async def list_managed_pix_keys(self, account_id: int) -> list[ManagedPixKey]:
        rows = await self._all(
            "SELECT id, key_type, key_value, created_at FROM pix_keys "
            "WHERE account_id = %s ORDER BY created_at, id", (account_id,),
        )
        return [ManagedPixKey(r["id"], r["key_type"], r["key_value"], r["created_at"]) for r in rows]

    async def get_pix_key_material(self, customer_id: int) -> PixKeyMaterial | None:
        row = await self._one(
            "SELECT c.document_id, u.email AS verified_email, c.phone_e164, c.phone_verified "
            "FROM customers c LEFT JOIN users u ON u.customer_id = c.id "
            "AND u.email_verified IS TRUE AND u.email IS NOT NULL "
            "WHERE c.id = %s ORDER BY u.id LIMIT 1", (customer_id,),
        )
        return PixKeyMaterial(**row) if row else None

    async def find_pix_key_by_type(self, account_id: int, key_type: str) -> ManagedPixKey | None:
        row = await self._one(
            "SELECT id, key_type, key_value, created_at FROM pix_keys "
            "WHERE account_id = %s AND key_type = %s ORDER BY id LIMIT 1", (account_id, key_type),
        )
        return ManagedPixKey(row["id"], row["key_type"], row["key_value"], row["created_at"]) if row else None

    async def insert_managed_pix_key(self, account_id: int, key_type: str, key_value: str) -> ManagedPixKey | None:
        try:
            await self._conn.execute(
                "INSERT INTO pix_keys (account_id, key_type, key_value) VALUES (%s, %s, %s)",
                (account_id, key_type, key_value),
            )
        except IntegrityError as exc:
            # MariaDB reports duplicate key as error 1062; other integrity failures remain visible.
            if exc.args and exc.args[0] == 1062:
                return None
            raise
        row = await self._one(
            "SELECT id, key_type, key_value, created_at FROM pix_keys "
            "WHERE account_id = %s AND key_value = %s", (account_id, key_value),
        )
        return ManagedPixKey(row["id"], row["key_type"], row["key_value"], row["created_at"]) if row else None

    async def delete_pix_key(self, account_id: int, key_id: int) -> bool:
        cursor = await self._conn.execute(
            "DELETE FROM pix_keys WHERE account_id = %s AND id = %s", (account_id, key_id)
        )
        return cursor.rowcount > 0

    async def list_payment_cards(self, customer_id: int) -> list[PaymentCard]:
        rows = await self._all(
            "SELECT pc.id, pc.account_id, pc.card_type, pc.brand, pc.last_four, pc.status, pc.created_at, pc.expires_at "
            "FROM payment_cards pc JOIN accounts a ON a.id = pc.account_id "
            "WHERE a.customer_id = %s ORDER BY pc.created_at DESC, pc.id DESC",
            (customer_id,),
        )
        return [PaymentCard(**row) for row in rows]

    async def get_payment_card(self, customer_id: int, card_id: int) -> PaymentCard | None:
        row = await self._one(
            "SELECT pc.id, pc.account_id, pc.card_type, pc.brand, pc.last_four, pc.status, pc.created_at, pc.expires_at "
            "FROM payment_cards pc JOIN accounts a ON a.id = pc.account_id "
            "WHERE a.customer_id = %s AND pc.id = %s",
            (customer_id, card_id),
        )
        return PaymentCard(**row) if row else None

    async def insert_payment_card(self, account_id: int, card_type: str, last_four: str) -> PaymentCard | None:
        account = await self._one(
            "SELECT id FROM accounts WHERE id = %s AND status = 'active'", (account_id,),
        )
        if account is None:
            return None
        row = await self._one(
            "INSERT INTO payment_cards (account_id, card_type, last_four) VALUES (%s, %s, %s) "
            "RETURNING id, account_id, card_type, brand, last_four, status, created_at, expires_at",
            (account_id, card_type, last_four),
        )
        return PaymentCard(**row) if row else None

    async def set_payment_card_status(self, customer_id: int, card_id: int, status: str) -> PaymentCard | None:
        await self._conn.execute(
            "UPDATE payment_cards pc JOIN accounts a ON a.id = pc.account_id "
            "SET pc.status = %s WHERE a.customer_id = %s AND pc.id = %s",
            (status, customer_id, card_id),
        )
        row = await self._one(
            "SELECT pc.id, pc.account_id, pc.card_type, pc.brand, pc.last_four, pc.status, pc.created_at, pc.expires_at "
            "FROM payment_cards pc JOIN accounts a ON a.id = pc.account_id "
            "WHERE a.customer_id = %s AND pc.id = %s", (customer_id, card_id),
        )
        return PaymentCard(**row) if row else None

    async def lookup_pix_key(self, identifier: str) -> LookupRow | None:
        row = await self._one(_PIX_KEY_LOOKUP_SQL, {"identifier": identifier})
        if row is None:
            canonical = canonical_pix_identifier(identifier)
            if canonical and canonical != identifier:
                row = await self._one(_PIX_KEY_LOOKUP_SQL, {"identifier": canonical})
        return LookupRow(row["account_number"], row["status"], row["full_name"]) if row else None

    async def list_transactions(
        self, account_id: int, *, kind: str | None, limit: int, offset: int
    ) -> list[StatementRow]:
        params: dict[str, Any] = {"account_id": account_id, "limit": limit, "offset": offset}
        if kind is not None:
            params["kind"] = kind
        sql = _STATEMENT_SQL.format(kind_filter=_KIND_FILTER if kind is not None else "")
        return [StatementRow(**row) for row in await self._all(sql, params)]

    async def count_transactions(self, account_id: int, kind: str | None) -> int:
        params: dict[str, Any] = {"account_id": account_id}
        if kind is not None:
            params["kind"] = kind
        sql = _COUNT_SQL.format(kind_filter=_KIND_FILTER if kind is not None else "")
        row = await self._required(sql, params)
        return int(row["total"])

    async def find_receipt(self, transaction_id: int, account_id: int) -> ReceiptRow | None:
        row = await self._one(_RECEIPT_SQL, {"transaction_id": transaction_id, "account_id": account_id})
        return ReceiptRow(**row) if row else None

    async def lookup_account(self, identifier: str) -> LookupRow | None:
        row = await self._one(_LOOKUP_SQL, {"identifier": identifier})
        if row is None:
            canonical = canonical_pix_identifier(identifier)
            if canonical and canonical != identifier:
                row = await self._one(_LOOKUP_SQL, {"identifier": canonical})
        if row is None:
            return None
        return LookupRow(
            account_number=row["account_number"], status=row["status"], full_name=row["full_name"]
        )

    async def resolve_account_id(self, identifier: str) -> int | None:
        direct = await self._one("SELECT id FROM accounts WHERE account_number = %s", (identifier,))
        if direct:
            return int(direct["id"])
        via_key = await self._one("SELECT account_id AS id FROM pix_keys WHERE key_value = %s", (identifier,))
        if via_key:
            return int(via_key["id"])
        canonical = canonical_pix_identifier(identifier)
        if canonical and canonical != identifier:
            via_key = await self._one(
                "SELECT account_id AS id FROM pix_keys WHERE key_value = %s", (canonical,)
            )
        return int(via_key["id"]) if via_key else None

    # ------------------------------------------------------------------- escritas
    async def lock_account(self, account_id: int) -> LockedAccount | None:
        row = await self._one(_LOCK_ACCOUNT_SQL, (account_id,))
        return LockedAccount(**row) if row else None

    async def find_idempotent_transaction(
        self, source_account_id: int, idempotency_key: str
    ) -> IdempotentTransaction | None:
        row = await self._one(
            "SELECT id, dest_account_id, amount_cents, status, failure_reason, biller_name, created_at "
            "FROM transactions WHERE source_account_id = %s AND idempotency_key = %s",
            (source_account_id, idempotency_key),
        )
        return IdempotentTransaction(**row) if row else None

    async def debit(self, account_id: int, amount_cents: int) -> None:
        await self._conn.execute(
            "UPDATE accounts SET balance_cents = balance_cents - %s WHERE id = %s",
            (amount_cents, account_id),
        )

    async def credit(self, account_id: int, amount_cents: int) -> None:
        await self._conn.execute(
            "UPDATE accounts SET balance_cents = balance_cents + %s WHERE id = %s",
            (amount_cents, account_id),
        )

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
    ) -> CreatedTransaction:
        row = await self._required(
            "INSERT INTO transactions"
            " (source_account_id, dest_account_id, amount_cents, kind, status, failure_reason, idempotency_key, biller_name)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id, created_at",
            (source_account_id, dest_account_id, amount_cents, kind, status, failure_reason, idempotency_key, biller_name),
        )
        return CreatedTransaction(id=row["id"], created_at=row["created_at"])

    # ------------------------------------------------------------------ auxiliares
    async def _all(self, query: str, params: Params) -> list[dict[str, Any]]:
        cursor = await self._conn.execute(query, params)
        return await cursor.fetchall()

    async def _one(self, query: str, params: Params) -> dict[str, Any] | None:
        cursor = await self._conn.execute(query, params)
        return await cursor.fetchone()

    async def _required(self, query: str, params: Params) -> dict[str, Any]:
        row = await self._one(query, params)
        if row is None:
            raise RuntimeError("a consulta deveria retornar uma linha e nao retornou")
        return row


class MariaDBAccountsDatabase:
    """Entrega um repositório com conexão do pool durante o bloco `async with`."""

    def __init__(self, pool: Any) -> None:
        self._pool = pool

    @asynccontextmanager
    async def repository(self) -> AsyncIterator[MariaDBAccountsRepository]:
        async with self._pool.connection() as conn:
            yield MariaDBAccountsRepository(conn)


# Compatibility aliases for older tests/imports; both names use the MariaDB adapter.
PostgresAccountsRepository = MariaDBAccountsRepository
PostgresAccountsDatabase = MariaDBAccountsDatabase
