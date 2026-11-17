from pydantic import Field, SecretStr

from aurora_common.settings import DatabaseSettings


class AccountsSettings(DatabaseSettings):
    """Variáveis do accounts-api (além das de banco e porta herdadas)."""

    jwt_secret: SecretStr
    billers_account_number: str = "BILLERS-0"

    schedule_batch_size: int = Field(default=20, ge=1, le=50)
    schedule_poll_seconds: float = Field(default=5.0, ge=1, le=60)
