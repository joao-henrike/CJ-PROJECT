"""Verificação de disponibilidade do banco (sem depender do driver: testável isoladamente)."""

import asyncio
from typing import Any

from aurora_common.errors import error_message
from aurora_common.jsonlog import log_event

HEALTH_CHECK_TIMEOUT_SECONDS = 5.0


class DatabaseUnavailableError(Exception):
    """O banco não respondeu depois de todas as tentativas de inicialização."""


async def ping(pool: Any, *, timeout: float = HEALTH_CHECK_TIMEOUT_SECONDS) -> None:
    """`SELECT 1` — levanta exceção se o banco não responder dentro do prazo."""
    async with pool.connection(timeout=timeout) as conn:
        cursor = await conn.execute("SELECT 1")
        # Consume and close the result before releasing the connection to the pool.
        # Async drivers may keep an active cursor on the connection until it is read.
        row = await cursor.fetchone()
        if row is None:
            raise RuntimeError("SELECT 1 did not return a row")


async def wait_for_db(pool: Any, *, retries: int = 20, delay_seconds: float = 2.0) -> None:
    """Espera o banco ficar disponível (equivale ao `waitForDb` do Node: 20 x 2s)."""
    last_error = "desconhecido"
    for attempt in range(1, retries + 1):
        try:
            await ping(pool)
        except Exception as exc:
            last_error = error_message(exc)
            log_event("db_connect_retry", level="warn", attempt=attempt, error=last_error)
            if attempt < retries:
                await asyncio.sleep(delay_seconds)
        else:
            log_event("db_connected", attempt=attempt)
            return
    raise DatabaseUnavailableError(
        f"Nao foi possivel conectar ao banco apos varias tentativas (ultimo erro: {last_error})"
    )
