#!/bin/sh
# Roda a suite completa do backend, servico por servico (cada um tem seu pacote `tests`).
#
# Sem as variaveis DB_* os testes de integracao sao PULADOS (os unitarios sempre rodam).
# Exige: pip install -r requirements-test.txt
set -eu
cd "$(dirname "$0")"

if [ -n "${DB_HOST:-}" ] && [ -n "${DB_USER:-}" ] && [ -n "${DB_PASSWORD:-}" ] && [ -n "${DB_NAME:-}" ]; then
  echo "==> MariaDB preflight (conexão real do driver asyncmy)"
  python - <<'PY'
import asyncio
import os
import asyncmy

async def main() -> None:
    connection = None
    try:
        connection = await asyncmy.connect(
            host=os.environ["DB_HOST"],
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            db=os.environ["DB_NAME"],
            connect_timeout=5,
            charset="utf8mb4",
            autocommit=True,
        )
        async with connection.cursor() as cursor:
            await cursor.execute("SELECT 1")
            row = await cursor.fetchone()
        if row is None or row[0] != 1:
            raise RuntimeError("SELECT 1 retornou um resultado inesperado")
        print("PASS: asyncmy conectou ao MariaDB e executou SELECT 1")
    except Exception as exc:
        code = exc.args[0] if exc.args and isinstance(exc.args[0], int) else "não numérico"
        print(f"FAIL: asyncmy {type(exc).__name__}; código={code}")
        raise
    finally:
        if connection is not None:
            connection.close()

asyncio.run(main())
PY
fi

echo "==> common (lib compartilhada: testes unitarios)"
(cd common && PYTHONPATH=. python -m pytest tests -q)

for service in auth-service accounts-api payments-service; do
  echo "==> $service"
  (cd "$service" && python -m pytest -q)
done
