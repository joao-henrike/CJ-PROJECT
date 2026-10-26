"""Pool de conexões PostgreSQL (psycopg 3, assíncrono)."""

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from aurora_common.settings import DatabaseSettings

POOL_MAX_SIZE = 5  # deixa folga no PostgreSQL: 10 replicas máximas usariam 100 conexões só nos dois serviços


def create_pool(settings: DatabaseSettings, *, application_name: str) -> AsyncConnectionPool:
    """Cria o pool (ainda fechado; chame `await pool.open()`).

    Autocommit ligado: leituras simples não deixam transação aberta, e escritas
    que precisam de atomicidade usam `conn.transaction()` de forma explícita.
    Linhas chegam como `dict`, então o código acessa colunas pelo nome.
    """
    return AsyncConnectionPool(
        min_size=1,
        max_size=POOL_MAX_SIZE,
        open=False,
        check=AsyncConnectionPool.check_connection,
        kwargs={
            "host": settings.db_host,
            "port": settings.db_port,
            "dbname": settings.db_name,
            "user": settings.db_user,
            "password": settings.db_password.get_secret_value(),
            "application_name": application_name,
            "connect_timeout": 5,
            "autocommit": True,
            "row_factory": dict_row,
        },
    )
