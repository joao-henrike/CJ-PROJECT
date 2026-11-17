"""Configuração por ambiente (12-factor), tipada e validada na subida."""

from typing import TypeVar

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from aurora_common.jsonlog import log_event


LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


class ServiceSettings(BaseSettings):
    """Variáveis comuns a todos os serviços.

    `env_ignore_empty`: o docker-compose repassa `${VAR}` como string vazia
    quando a variável não está no .env; vazio deve significar "não definido".
    """

    model_config = SettingsConfigDict(extra="ignore", env_ignore_empty=True)

    port: int = Field(default=3000, ge=1, le=65535)
    log_level: str = "INFO"
    max_inflight_requests: int = Field(default=64, ge=4, le=256)

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        level = value.strip().upper()
        if level not in LOG_LEVELS:
            raise ValueError(f"use um destes: {', '.join(LOG_LEVELS)}")
        return level


class DatabaseSettings(ServiceSettings):
    """Conexão com MariaDB (mantém os nomes DB_* usados pelo Compose)."""

    db_host: str = "localhost"
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_user: str
    db_password: SecretStr
    db_name: str
    db_pool_max_size: int = Field(default=8, ge=1, le=32)
    db_pool_wait_seconds: float = Field(default=2.0, gt=0, le=15)


SettingsT = TypeVar("SettingsT", bound=ServiceSettings)


def load_settings(settings_cls: type[SettingsT]) -> SettingsT:
    """Carrega a configuração ou encerra o processo com um log `fatal` claro.

    Só nomes de variável e o tipo do problema são registrados — nunca os valores
    (podem ser segredos).
    """
    try:
        return settings_cls()
    except ValidationError as exc:
        problems = [
            f"{'.'.join(str(part).upper() for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        ]
        log_event("startup_error", level="fatal", reason="configuracao invalida", problems=problems)
        raise SystemExit(1) from exc
