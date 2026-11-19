"""Persistência de autenticação via SQL parametrizado em MariaDB."""

from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

from asyncmy.errors import IntegrityError

from auth_service.errors import DuplicateDocumentError, DuplicateUsernameError, DuplicateEmailError
from auth_service.models import GoogleUser, LocalUser

_LOCAL_USER_SQL = """
SELECT u.id, u.password_hash, u.customer_id, c.full_name
  FROM users u
  JOIN customers c ON c.id = u.customer_id
 WHERE u.username = %s AND u.auth_provider = 'local'
"""

_GOOGLE_USER_SQL = """
SELECT u.id, u.customer_id, c.full_name
  FROM users u
  JOIN customers c ON c.id = u.customer_id
 WHERE u.google_sub = %s
"""

_INSERT_CUSTOMER_SQL = ("INSERT INTO customers (full_name, document_id, contact_email, phone_e164) "
                        "VALUES (%s, %s, %s, %s) RETURNING id")

_INSERT_USER_SQL = """
INSERT INTO users (customer_id, username, password_hash, auth_provider, google_sub, email, email_verified)
VALUES (%s, %s, %s, %s, %s, %s, %s)
RETURNING id
"""

_INSERT_ACCOUNT_SQL = "INSERT INTO accounts (customer_id, account_number, balance_cents) VALUES (%s, %s, 0) RETURNING id"
_INSERT_PIX_KEY_SQL = "INSERT INTO pix_keys (account_id, key_type, key_value) VALUES (%s, %s, %s)"


def _violates(error: IntegrityError, column: str) -> bool:
    """Identifica a chave única pelo nome do índice reportado pelo MariaDB."""
    return column.lower() in str(error).lower()


class MariaDBAuthRepository:
    """Implementa `AuthRepository` sobre uma conexão MariaDB exclusiva."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn

    def transaction(self) -> AbstractAsyncContextManager[Any]:
        return self._conn.transaction()

    # ------------------------------------------------------------------ leituras
    async def find_local_user(self, username: str) -> LocalUser | None:
        row = await self._one(_LOCAL_USER_SQL, (username,))
        return LocalUser(**row) if row else None

    async def find_google_user(self, google_sub: str) -> GoogleUser | None:
        row = await self._one(_GOOGLE_USER_SQL, (google_sub,))
        return GoogleUser(**row) if row else None

    async def username_exists(self, username: str) -> bool:
        return await self._one("SELECT id FROM users WHERE username = %s", (username,)) is not None

    async def document_exists(self, document_id: str) -> bool:
        # Funciona mesmo antes da migração normalizar os CPFs já existentes.
        return await self._one(
            "SELECT id FROM customers WHERE REGEXP_REPLACE(document_id, '[^0-9]', '') = %s",
            (document_id,),
        ) is not None

    async def email_exists(self, email: str) -> bool:
        return await self._one("SELECT id FROM users WHERE email = %s", (email,)) is not None

    # ------------------------------------------------------------------- escritas
    async def insert_customer(
        self, full_name: str, document_id: str | None,
        contact_email: str | None = None, phone_e164: str | None = None,
    ) -> int:
        try:
            row = await self._required(_INSERT_CUSTOMER_SQL, (full_name, document_id, contact_email, phone_e164))
        except IntegrityError as exc:
            if _violates(exc, "document_id"):
                raise DuplicateDocumentError(document_id) from exc
            raise
        return int(row["id"])

    async def insert_user(
        self,
        *,
        customer_id: int,
        username: str | None,
        password_hash: str | None,
        auth_provider: str,
        google_sub: str | None,
        email: str | None,
        email_verified: bool = False,
    ) -> int:
        try:
            row = await self._required(
                _INSERT_USER_SQL,
                (customer_id, username, password_hash, auth_provider, google_sub, email, email_verified),
            )
        except IntegrityError as exc:
            if _violates(exc, "username"):
                raise DuplicateUsernameError(username) from exc
            if _violates(exc, "email"):
                raise DuplicateEmailError(email) from exc
            raise
        return int(row["id"])

    async def next_account_sequence(self) -> int:
        row = await self._required("SELECT NEXT VALUE FOR account_number_seq AS n", ())
        return int(row["n"])

    async def insert_account(self, customer_id: int, account_number: str) -> int:
        row = await self._required(_INSERT_ACCOUNT_SQL, (customer_id, account_number))
        return int(row["id"])

    async def insert_pix_key(self, account_id: int, key_type: str, key_value: str) -> None:
        await self._conn.execute(_INSERT_PIX_KEY_SQL, (account_id, key_type, key_value))

    async def create_session(
        self, *, session_id: str, user_id: int, customer_id: int, username: str | None,
        device_label: str, user_agent: str | None, ip_address: str | None,
    ) -> None:
        await self._conn.execute(
            "INSERT INTO auth_sessions "
            "(session_id,user_id,customer_id,username,device_label,user_agent,ip_address) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (session_id, user_id, customer_id, (username or "")[:160] or None,
             device_label[:200], user_agent, (ip_address or "")[:64] or None),
        )

    async def record_access_event(
        self, *, user_id: int | None, customer_id: int | None, username: str | None,
        event_type: str, success: bool, ip_address: str | None, user_agent: str | None,
        session_id: str | None = None,
    ) -> None:
        await self._conn.execute(
            "INSERT INTO auth_access_events "
            "(user_id,customer_id,username,event_type,success,ip_address,user_agent,session_id) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (user_id, customer_id, (username or "")[:160] or None, event_type, success,
             (ip_address or "")[:64] or None, user_agent, session_id),
        )

    async def update_local_password(self, username: str, expected_hash: str, new_hash: str) -> bool:
        """Troca a senha somente se o hash verificado ainda for o atual."""
        cursor = await self._conn.execute(
            "UPDATE users SET password_hash = %s "
            "WHERE username = %s AND auth_provider = 'local' AND password_hash = %s",
            (new_hash, username, expected_hash),
        )
        return cursor.rowcount > 0

    async def update_google_email(self, google_sub: str, email: str | None, email_verified: bool) -> None:
        await self._conn.execute(
            "UPDATE users SET email = %s, email_verified = %s WHERE google_sub = %s",
            (email if email_verified else None, email_verified, google_sub),
        )
        # Se o e-mail mudou/deixou de ser verificado, remova a chave Pix antiga.
        await self._conn.execute(
            "DELETE FROM pix_keys WHERE key_type = 'email' "
            "AND account_id IN (SELECT a.id FROM accounts a JOIN users u ON u.customer_id = a.customer_id "
            "WHERE u.google_sub = %s) AND (%s = FALSE OR key_value <> %s)",
            (google_sub, email_verified, email if email_verified and email else ""),
        )

    # --------------------------- Cadastro de email em duas fases (MariaDB)
    async def delete_expired_signup_challenges(self) -> None:
        await self._conn.execute(
            "DELETE FROM email_signup_challenges WHERE expires_at < UTC_TIMESTAMP(6)"
        )

    async def insert_signup_challenge(
        self, *, challenge_id: str, full_name: str, username: str,
        document_id: str | None, password_hash: str, email: str,
        phone_e164: str | None, code_hmac: str, expires_at,
    ) -> None:
        await self._conn.execute(
            "INSERT INTO email_signup_challenges "
            "(challenge_id, full_name, username, document_id, password_hash, email, phone_e164, code_hmac, expires_at, sent_at) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,UTC_TIMESTAMP(6))",
            (challenge_id, full_name, username, document_id, password_hash, email,
             phone_e164, code_hmac, expires_at),
        )

    async def find_signup_challenge(self, challenge_id: str, *, for_update: bool = False) -> dict | None:
        sql = "SELECT * FROM email_signup_challenges WHERE challenge_id = %s"
        if for_update:
            sql += " FOR UPDATE"
        return await self._one(sql, (challenge_id,))

    async def increment_signup_failures(self, challenge_id: str) -> None:
        await self._conn.execute(
            "UPDATE email_signup_challenges SET failed_attempts = LEAST(failed_attempts + 1, 5) "
            "WHERE challenge_id = %s", (challenge_id,),
        )

    async def reset_signup_code(self, challenge_id: str, code_hmac: str, expires_at) -> None:
        await self._conn.execute(
            "UPDATE email_signup_challenges SET code_hmac = %s, failed_attempts = 0, "
            "expires_at = %s, sent_at = UTC_TIMESTAMP(6) WHERE challenge_id = %s",
            (code_hmac, expires_at, challenge_id),
        )

    async def delete_signup_challenge(self, challenge_id: str) -> None:
        await self._conn.execute(
            "DELETE FROM email_signup_challenges WHERE challenge_id = %s", (challenge_id,),
        )

    # ------------------------------------------------------------------ auxiliares
    async def _one(self, query: str, params: Any) -> dict[str, Any] | None:
        cursor = await self._conn.execute(query, params)
        return await cursor.fetchone()

    async def _required(self, query: str, params: Any) -> dict[str, Any]:
        row = await self._one(query, params)
        if row is None:
            raise RuntimeError("a consulta deveria retornar uma linha e nao retornou")
        return row


class MariaDBAuthDatabase:
    """Entrega um repositório com conexão do pool durante o bloco `async with`."""

    def __init__(self, pool: Any) -> None:
        self._pool = pool

    @asynccontextmanager
    async def repository(self) -> AsyncIterator[MariaDBAuthRepository]:
        async with self._pool.connection() as conn:
            yield MariaDBAuthRepository(conn)


# Compatibility aliases for older tests/imports; both names use the MariaDB adapter.
PostgresAuthRepository = MariaDBAuthRepository
PostgresAuthDatabase = MariaDBAuthDatabase
