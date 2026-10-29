"""Erros esperados e tradução segura de falhas inesperadas do banco/API."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from aurora_common.jsonlog import log_event

INTERNAL_ERROR_MESSAGE = "erro interno"


def error_message(exc: BaseException) -> str:
    """Retorna mensagem útil sem registrar valores de dados vindos do MariaDB.

    Erros do driver MariaDB incluem, em alguns casos, o valor duplicado no texto.
    Para evitar vazar CPF/e-mail/saldo em logs, registramos apenas o código SQL.
    Drivers fora do MariaDB mantêm a mensagem principal quando oferecem `diag`.
    """
    if type(exc).__module__.startswith("asyncmy"):
        code = exc.args[0] if exc.args and isinstance(exc.args[0], int) else "desconhecido"
        return f"erro MariaDB (código {code})"
    primary = getattr(getattr(exc, "diag", None), "message_primary", None)
    return primary if isinstance(primary, str) and primary else str(exc)


class AppError(Exception):
    """Erro de negócio/validação com status HTTP e mensagem exibida ao cliente.

    A mensagem é contrato: o frontend mostra `{"error": <message>}` na tela.
    """

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


@contextmanager
def internal_errors(event: str, **context: Any) -> Iterator[None]:
    """Converte falhas inesperadas em HTTP 500, sem expor detalhes ao cliente."""
    try:
        yield
    except AppError:
        raise
    except Exception as exc:
        log_event(event, level="error", **context, error=error_message(exc))
        raise AppError(500, INTERNAL_ERROR_MESSAGE) from exc
