"""Acesso ao PostgreSQL: SQL puro e sempre parametrizado (nenhum dado do cliente entra no texto da query)."""

from collections.abc import AsyncIterator, Mapping, Sequence
import json
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

from psycopg import AsyncConnection
from psycopg.rows import DictRow
from psycopg_pool import AsyncConnectionPool

from accounts_api.models import (
    AccountSummary,
    CreatedTransaction,
    LockedAccount,
    IdempotencyRecord,
    LookupRow,
    PixKey,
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
SELECT id, account_number, balance_cents, status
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
 WHERE (t.source_account_id = %(account_id)s OR t.dest_account_id = %(account_id)s) {kind_filter}
 ORDER BY t.created_at DESC, t.id DESC
 LIMIT %(limit)s OFFSET %(offset)s
"""

_COUNT_SQL = """
SELECT COUNT(*)::int AS total
  FROM transactions t
 WHERE (t.source_account_id = %(account_id)s OR t.dest_account_id = %(account_id)s) {kind_filter}
"""

_RECEIPT_SQL = """
SELECT t.id, t.kind, t.status, t.failure_reason, t.amount_cents, t.created_at,
       t.source_account_id,
       src.account_number AS source_number, srcc.full_name AS source_name,
       dst.account_number AS dest_number,   dstc.full_name AS dest_name
  FROM transactions t
  LEFT JOIN accounts src   ON src.id   = t.source_account_id
  LEFT JOIN accounts dst   ON dst.id   = t.dest_account_id
  LEFT JOIN customers srcc ON srcc.id  = src.customer_id
  LEFT JOIN customers dstc ON dstc.id  = dst.customer_id
 WHERE t.id = %(transaction_id)s
   AND (t.source_account_id = %(account_id)s OR t.dest_account_id = %(account_id)s)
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


class PostgresAccountsRepository:
    """Implementa `AccountsRepository` sobre uma conexão psycopg exclusiva."""

    def __init__(self, conn: AsyncConnection[DictRow]) -> None:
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
            return None
        return LookupRow(account_number=row["account_number"], status=row["status"], full_name=row["full_name"])

    async def resolve_account_id(self, identifier: str) -> int | None:
        direct = await self._one("SELECT id FROM accounts WHERE account_number = %s", (identifier,))
        if direct:
            return int(direct["id"])
        via_key = await self._one("SELECT account_id AS id FROM pix_keys WHERE key_value = %s", (identifier,))
        return int(via_key["id"]) if via_key else None

    # ---------------------------------------------------------- idempotência
    async def claim_idempotency(
        self,
        *,
        customer_id: int,
        scope: str,
        key_value: str,
        request_hash: str,
    ) -> IdempotencyRecord:
        await self._conn.execute(
            "DELETE FROM idempotency_keys "
            "WHERE customer_id = %s AND scope = %s "
            "AND created_at < now() - interval '24 hours'",
            (customer_id, scope),
        )
        row = await self._one(
            "INSERT INTO idempotency_keys "
            "(customer_id, scope, key_value, request_hash) "
            "VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (customer_id, scope, key_value) DO NOTHING "
            "RETURNING id, request_hash, response_status, response_body",
            (customer_id, scope, key_value, request_hash),
        )
        if row is not None:
            return IdempotencyRecord(
                id=int(row["id"]),
                request_hash=str(row["request_hash"]),
                response_status=row["response_status"],
                response_body=row["response_body"],
            )

        existing = await self._one(
            "SELECT id, request_hash, response_status, response_body "
            "FROM idempotency_keys "
            "WHERE customer_id = %s AND scope = %s AND key_value = %s "
            "FOR UPDATE",
            (customer_id, scope, key_value),
        )
        if existing is None:
            raise RuntimeError("registro de idempotencia desapareceu")
        return IdempotencyRecord(
            id=int(existing["id"]),
            request_hash=str(existing["request_hash"]),
            response_status=existing["response_status"],
            response_body=existing["response_body"],
        )

    async def complete_idempotency(
        self,
        record_id: int,
        *,
        response_status: int,
        response_body: dict[str, Any],
    ) -> None:
        await self._conn.execute(
            "UPDATE idempotency_keys "
            "SET response_status = %s, response_body = %s::jsonb, completed_at = now() "
            "WHERE id = %s",
            (response_status, json.dumps(response_body, ensure_ascii=False, separators=(',', ':')), record_id),
        )

    # ------------------------------------------------------------------- escritas
    async def lock_account(self, account_id: int) -> LockedAccount | None:
        row = await self._one(_LOCK_ACCOUNT_SQL, (account_id,))
        return LockedAccount(**row) if row else None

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
    ) -> CreatedTransaction:
        row = await self._required(
            "INSERT INTO transactions"
            " (source_account_id, dest_account_id, amount_cents, kind, status, failure_reason)"
            " VALUES (%s, %s, %s, %s, %s, %s) RETURNING id, created_at",
            (source_account_id, dest_account_id, amount_cents, kind, status, failure_reason),
        )
        return CreatedTransaction(id=row["id"], created_at=row["created_at"])

    # ------------------------------------------------------------------ auxiliares
    async def _all(self, query: str, params: Params) -> list[DictRow]:
        cursor = await self._conn.execute(query, params)
        return await cursor.fetchall()

    async def _one(self, query: str, params: Params) -> DictRow | None:
        cursor = await self._conn.execute(query, params)
        return await cursor.fetchone()

    async def _required(self, query: str, params: Params) -> DictRow:
        row = await self._one(query, params)
        if row is None:
            raise RuntimeError("a consulta deveria retornar uma linha e nao retornou")
        return row


class PostgresAccountsDatabase:
    """Entrega um repositório com conexão do pool durante o bloco `async with`."""

    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    @asynccontextmanager
    async def repository(self) -> AsyncIterator[PostgresAccountsRepository]:
        async with self._pool.connection() as conn:
            yield PostgresAccountsRepository(conn)
