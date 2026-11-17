"""Async MariaDB pool shared by the FastAPI services.

The adapter keeps the small interface used by the repositories (connection,
execute, transaction) and avoids introducing an ORM or rewriting service logic.
"""
import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any

import asyncmy
from asyncmy.cursors import DictCursor
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

from aurora_common.errors import AppError

from aurora_common.settings import DatabaseSettings

POOL_MAX_SIZE = 8  # legacy import compatibility; effective limit comes from settings


class MariaDBCursor:
    """Small async cursor wrapper with dictionary rows."""

    def __init__(self, cursor: Any) -> None:
        self._cursor = cursor
        self._rowcount = cursor.rowcount

    @property
    def rowcount(self) -> int:
        return self._rowcount

    async def close(self) -> None:
        await self._cursor.close()

    async def fetchone(self) -> dict[str, Any] | None:
        try:
            return await self._cursor.fetchone()
        finally:
            await self._cursor.close()

    async def fetchall(self) -> list[dict[str, Any]]:
        try:
            return await self._cursor.fetchall()
        finally:
            await self._cursor.close()


class MariaDBConnection:
    """Expose the repository connection API over an asyncmy connection."""

    def __init__(self, connection: Any) -> None:
        self._connection = connection

    async def execute(self, query: str, params: Any = None) -> MariaDBCursor:
        # Keep the direct cursor API; supported alongside the awaitable cursor form.
        cursor = self._connection.cursor(DictCursor)
        try:
            await cursor.execute(query, params)
        except BaseException:
            await cursor.close()
            raise
        result = MariaDBCursor(cursor)
        if cursor.description is None:
            await result.close()
        return result

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[None]:
        await self._connection.begin()
        try:
            yield
        except BaseException:
            await self._connection.rollback()
            raise
        else:
            await self._connection.commit()


class MariaDBPool:
    """Lifecycle-compatible wrapper around asyncmy's connection pool."""

    def __init__(self, settings: DatabaseSettings, registry: CollectorRegistry | None = None) -> None:
        self._settings = settings
        self._pool: Any | None = None
        self._active = Gauge("bank_db_pool_in_use", "Connections checked out", registry=registry) if registry is not None else None
        self._wait = Histogram("bank_db_pool_wait_seconds", "Time waiting for a connection", registry=registry) if registry is not None else None
        self._timeouts = Counter("bank_db_pool_timeouts_total", "Connection acquisition timeouts", registry=registry) if registry is not None else None
        if registry is not None:
            Gauge("bank_db_pool_capacity", "Maximum connections per replica", registry=registry).set(settings.db_pool_max_size)

    async def open(self) -> None:
        if self._pool is not None:
            return
        self._pool = await asyncmy.create_pool(
            host=self._settings.db_host,
            port=self._settings.db_port,
            db=self._settings.db_name,
            user=self._settings.db_user,
            password=self._settings.db_password.get_secret_value(),
            minsize=1,
            maxsize=self._settings.db_pool_max_size,
            connect_timeout=5,
            charset="utf8mb4",
            autocommit=True,
        )

    async def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            await self._pool.wait_closed()
            self._pool = None

    @asynccontextmanager
    async def connection(self, *, timeout: float | None = None) -> AsyncIterator[MariaDBConnection]:
        """Acquire a pooled connection and honor the healthcheck timeout if set."""
        if self._pool is None:
            raise RuntimeError("MariaDB connection pool has not been opened")
        if timeout is not None:
            # Explicit health timeout covers SELECT 1 as before.
            async with asyncio.timeout(timeout):
                async with self._pool.acquire() as connection:
                    yield MariaDBConnection(connection)
            return
        # Bound acquisition only, never cancel an ongoing financial transaction
        # because it exceeded the queue deadline.
        started = asyncio.get_running_loop().time()
        async with AsyncExitStack() as stack:
            try:
                async with asyncio.timeout(self._settings.db_pool_wait_seconds):
                    connection = await stack.enter_async_context(self._pool.acquire())
            except TimeoutError:
                if self._timeouts is not None:
                    self._timeouts.inc()
                raise AppError(503, "banco temporariamente ocupado") from None
            finally:
                if self._wait is not None:
                    self._wait.observe(asyncio.get_running_loop().time() - started)
            if self._active is not None:
                self._active.inc()
            try:
                yield MariaDBConnection(connection)
            finally:
                if self._active is not None:
                    self._active.dec()


def create_pool(settings: DatabaseSettings, *, application_name: str = "cj-bank", registry: CollectorRegistry | None = None) -> MariaDBPool:
    """Create a closed MariaDB pool; call await pool.open() during startup."""
    return MariaDBPool(settings, registry)
