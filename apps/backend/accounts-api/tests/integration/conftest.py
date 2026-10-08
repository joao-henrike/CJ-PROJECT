"""Fixtures de integração: exigem um Postgres inicializado com db/init/*.sql.

ATENÇÃO: estes testes ESCREVEM dados (transferências de verdade). Use um banco de
TESTE dedicado, nunca o usado em demonstrações.

Variáveis: DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME (e, opcionalmente,
JWT_SECRET e BILLERS_ACCOUNT_NUMBER). Sem as de banco, os testes são PULADOS.
"""

import os
from uuid import uuid4

import pytest
from aurora_testing import legacy_access_token
from fastapi.testclient import TestClient

os.environ.setdefault("JWT_SECRET", "integration-" + "0" * 40)
os.environ.setdefault("BILLERS_ACCOUNT_NUMBER", "BILLERS-0")

from accounts_api.main import create_app
from accounts_api.settings import AccountsSettings

JWT_SECRET = os.environ["JWT_SECRET"]
BILLERS = os.environ["BILLERS_ACCOUNT_NUMBER"]


def token_for(customer_id: int, username: str) -> str:
    """Mesmo formato que o auth-service do Node emitia (sub numérico): prova a compatibilidade."""
    return legacy_access_token(customer_id, username, JWT_SECRET)


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


T1 = token_for(1, "cliente1")
T2 = token_for(2, "cliente2")
T3 = token_for(3, "cliente3")
T4 = token_for(4, "cliente4")  # saldo baixo no seed (R$ 750): usado em saldo insuficiente/concorrência
T5 = token_for(5, "cliente5")


@pytest.fixture(scope="module")
def client():
    missing = [name for name in ("DB_USER", "DB_PASSWORD", "DB_NAME") if not os.environ.get(name)]
    if missing:
        pytest.skip(f"banco de teste nao configurado (faltam: {', '.join(missing)})")
    app = create_app(AccountsSettings())
    # raise_server_exceptions=False: queremos ver a resposta 500 real, não a exceção no teste.
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def balance_of(client: TestClient, token: str) -> int:
    return client.get("/balance/me", headers=auth(token)).json()["balanceCents"]


def transfer(
    client: TestClient,
    token: str,
    dest: str,
    amount: int,
    *,
    idempotency_key: str | None = None,
    headers: dict[str, str] | None = None,
):
    request_headers = auth(token)
    request_headers.update(headers or {})
    request_headers["Idempotency-Key"] = idempotency_key or str(uuid4())
    return client.post("/transfers", headers=request_headers, json={"destIdentifier": dest, "amountCents": amount})
