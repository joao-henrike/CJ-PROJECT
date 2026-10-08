"""Log estruturado em JSON, no mesmo formato que os serviços Node emitiam.

    {"level":"info","service":"accounts-api","event":"startup","timestamp":"...Z","port":3000}

Loki/Grafana e a documentação do projeto consomem esses nomes de campo; por
isso o formato é parte do contrato, não um detalhe de implementação. Níveis
seguem o vocabulário do Node (`debug|info|warn|error|fatal`).
"""

import hashlib
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

LOGGER_NAME = "aurora"

_LEVELS: dict[str, int] = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warn": logging.WARNING,
    "error": logging.ERROR,
    "fatal": logging.CRITICAL,
}
_LEVEL_NAMES: dict[int, str] = {number: name for name, number in _LEVELS.items()}

# Evita que um valor gigante (ex.: username com 100 KB vindo de um atacante)
# inunde o Loki.
_MAX_FIELD_CHARS = 500
_PSEUDONYM_FIELDS = {
    "username",
    "email",
    "ip",
    "customerId",
    "sourceAccountId",
    "destAccountId",
}
_REDACT_FIELDS = {
    "password",
    "token",
    "authorization",
    "secret",
    "documentId",
    "document_id",
    "fullName",
    "amountCents",
    "destIdentifier",
    "billerName",
}
_REDACTED = "[REDACTED]"

_logger = logging.getLogger(LOGGER_NAME)
_logger.addHandler(logging.NullHandler())  # sem handler configurado (ex.: testes), não imprime nada


def log_event(event: str, *, level: str = "info", **fields: Any) -> None:
    """Registra um evento de negócio/operacional com campos livres."""
    _logger.log(_LEVELS[level], event, extra={"event": event, "fields": fields})


def _timestamp(epoch_seconds: float) -> str:
    moment = datetime.fromtimestamp(epoch_seconds, tz=timezone.utc)
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _clip(value: Any) -> Any:
    if isinstance(value, str) and len(value) > _MAX_FIELD_CHARS:
        return value[:_MAX_FIELD_CHARS] + "…"
    return value


def _sanitize_field(key: str, value: Any) -> Any:
    if key in _REDACT_FIELDS:
        return _REDACTED
    if key in _PSEUDONYM_FIELDS and value is not None:
        digest = hashlib.sha256(str(value).encode("utf-8")).hexdigest()
        return f"sha256:{digest[:16]}"
    return _clip(value)


class JsonFormatter(logging.Formatter):
    """Serializa registros como uma linha JSON: level, service, event, timestamp, ...campos."""

    def __init__(self, service: str) -> None:
        super().__init__()
        self._service = service

    def format(self, record: logging.LogRecord) -> str:
        event = getattr(record, "event", None)
        fields: dict[str, Any] = getattr(record, "fields", None) or {}
        if event is None:
            # Registro de biblioteca (uvicorn, psycopg...), não de `log_event`.
            event = record.name
            fields = {"message": record.getMessage()}
            if record.exc_info:
                fields["exception"] = self.formatException(record.exc_info)

        payload: dict[str, Any] = {
            "level": _LEVEL_NAMES.get(record.levelno, record.levelname.lower()),
            "service": self._service,
            "event": event,
            "timestamp": _timestamp(record.created),
        }
        for key, value in fields.items():
            payload[f"field_{key}" if key in payload else key] = _sanitize_field(key, value)
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str)


def configure_logging(service: str, level: str = "INFO") -> None:
    """Direciona todos os logs do processo para stdout em JSON."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    for noisy in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
