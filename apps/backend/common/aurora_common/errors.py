"""Erros esperados da aplicação e a tradução de falhas inesperadas em HTTP 500."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from aurora_common.jsonlog import log_event

INTERNAL_ERROR_MESSAGE = "erro interno"


def error_message(exc: BaseException) -> str:
    """Mensagem do erro para LOGS, sem dados do usuário.

    Em erros do PostgreSQL usa só a mensagem principal. O texto completo do psycopg
    inclui `DETAIL: Key (document_id)=(111.444.777-35) already exists`, o que vazaria
    CPF/e-mail nos logs; o `err.message` do `pg` (Node) nunca trouxe esse detalhe.
    """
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
    """Converte falhas inesperadas em 500 "erro interno", registrando `event`.

    Reproduz o `try/catch` por rota do Node: o detalhe do erro vai só para o log
    (nunca para o cliente) e erros esperados (`AppError`) passam intactos.
    """
    try:
        yield
    except AppError:
        raise
    except Exception as exc:
        log_event(event, level="error", **context, error=error_message(exc))
        raise AppError(500, INTERNAL_ERROR_MESSAGE) from exc
