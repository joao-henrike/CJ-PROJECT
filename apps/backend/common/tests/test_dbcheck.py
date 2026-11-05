"""Espera pelo banco: retry, logs e falha definitiva (com um pool falso)."""

import unittest
from contextlib import asynccontextmanager

from aurora_common.dbcheck import DatabaseUnavailableError, ping, wait_for_db


class FakeCursor:
    async def fetchone(self) -> tuple[int]:
        return (1,)


class FakeConnection:
    def __init__(self) -> None:
        self.queries: list[str] = []

    async def execute(self, query: str) -> FakeCursor:
        self.queries.append(query)
        return FakeCursor()


class FlakyPool:
    def __init__(self, failures: int) -> None:
        self.failures = failures
        self.attempts = 0
        self.timeouts: list[float | None] = []
        self.connection_used = FakeConnection()

    @asynccontextmanager
    async def connection(self, timeout: float | None = None):
        self.attempts += 1
        self.timeouts.append(timeout)
        if self.attempts <= self.failures:
            raise ConnectionError("connection refused")
        yield self.connection_used


class DbCheckTests(unittest.IsolatedAsyncioTestCase):
    async def test_ping_executa_select_1_com_timeout(self) -> None:
        pool = FlakyPool(failures=0)
        await ping(pool, timeout=3)
        self.assertEqual(pool.connection_used.queries, ["SELECT 1"])
        self.assertEqual(pool.timeouts, [3])

    async def test_conecta_de_primeira(self) -> None:
        pool = FlakyPool(failures=0)
        with self.assertLogs("aurora", level="INFO") as logs:
            await wait_for_db(pool, delay_seconds=0)
        self.assertEqual([(r.event, r.fields) for r in logs.records], [("db_connected", {"attempt": 1})])

    async def test_tenta_de_novo_ate_conectar(self) -> None:
        pool = FlakyPool(failures=2)
        with self.assertLogs("aurora", level="INFO") as logs:
            await wait_for_db(pool, retries=5, delay_seconds=0)
        self.assertEqual(
            [r.event for r in logs.records], ["db_connect_retry", "db_connect_retry", "db_connected"]
        )
        self.assertEqual(logs.records[0].fields, {"attempt": 1, "error": "connection refused"})
        self.assertEqual(logs.records[2].fields, {"attempt": 3})
        self.assertEqual(logs.records[0].levelname, "WARNING")  # 'warn' no JSON

    async def test_desiste_depois_de_todas_as_tentativas(self) -> None:
        pool = FlakyPool(failures=99)
        with self.assertLogs("aurora", level="WARNING"):
            with self.assertRaises(DatabaseUnavailableError):
                await wait_for_db(pool, retries=3, delay_seconds=0)
        self.assertEqual(pool.attempts, 3)


if __name__ == "__main__":
    unittest.main()
