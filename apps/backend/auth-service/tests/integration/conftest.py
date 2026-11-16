"""Fixtures de integração: exigem MariaDB 11.4 de teste inicializado com db/mariadb/*.sql.

Use infra/docker-compose.test.yml para a base descartável. Variáveis: DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME (e, opcionalmente, JWT_SECRET).
Sem elas, os testes de integração são PULADOS (os unitários continuam rodando).
"""

import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("JWT_SECRET", "integration-test-secret-with-enough-length-1234")

from auth_service.main import create_app  # noqa: E402
from auth_service.settings import AuthSettings  # noqa: E402

GOOGLE_ENABLED = {
    "google_client_id": "teste-client-id.apps.googleusercontent.com",
    "google_client_secret": "teste-client-secret-fake",
    "google_callback_url": "http://localhost:8080/api/auth/google/callback",
    "portal_base_url": "http://localhost:8080",
}
GOOGLE_DISABLED = {"google_client_id": None, "google_client_secret": None, "google_callback_url": None}


def _require_database() -> None:
    missing = [name for name in ("DB_USER", "DB_PASSWORD", "DB_NAME") if not os.environ.get(name)]
    if missing:
        pytest.skip(f"banco de teste nao configurado (faltam: {', '.join(missing)})")


def _client(**settings_overrides):
    _require_database()
    # Legacy contract fixtures validate old endpoints explicitly; new signup flow has separate tests.
    options = {"email_signup_required": False, **settings_overrides}
    app = create_app(AuthSettings(**options))
    # raise_server_exceptions=False: queremos ver a resposta 500 real, não a exceção no teste.
    return TestClient(app, follow_redirects=False, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def client():
    """App com login Google DESATIVADO (caminho "desativado com elegância")."""
    with _client(**GOOGLE_DISABLED) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def google_client():
    """App com credenciais Google (falsas) configuradas."""
    with _client(**GOOGLE_ENABLED) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def jwt_secret() -> str:
    return os.environ["JWT_SECRET"]
