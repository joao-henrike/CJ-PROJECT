from datetime import timedelta

from typing import Literal

from pydantic import Field, SecretStr, field_validator

from aurora_common.durations import parse_duration
from aurora_common.settings import DatabaseSettings


class AuthSettings(DatabaseSettings):
    """Variáveis do auth-service (além das de banco e porta herdadas).

    O login com Google é opcional: sem as três variáveis `GOOGLE_*` as rotas
    `/google*` respondem 501 em vez de impedir o serviço de subir.
    """

    jwt_secret: SecretStr
    jwt_expires_in: timedelta = timedelta(hours=1)  # aceita "1h", "30m", "7d" ou segundos
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    google_callback_url: str | None = None
    portal_base_url: str = "http://localhost:8080"
    email_signup_required: bool = True
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from_email: str | None = None
    smtp_security: Literal["starttls", "ssl"] = "starttls"

    @field_validator("jwt_expires_in", mode="before")
    @classmethod
    def _parse_expires_in(cls, value: object) -> object:
        return parse_duration(value) if isinstance(value, str) else value

    @property
    def google_enabled(self) -> bool:
        secret = self.google_client_secret.get_secret_value() if self.google_client_secret is not None else ""
        return bool(self.google_client_id and secret and self.google_callback_url)
