from pydantic import SecretStr, field_validator

from aurora_common.settings import DatabaseSettings


class AccountsSettings(DatabaseSettings):
    """Variáveis do accounts-api (além das de banco e porta herdadas)."""

    jwt_secret: SecretStr
    billers_account_number: str = "BILLERS-0"

    @field_validator("jwt_secret")
    @classmethod
    def _validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret) < 32 or secret.lower().startswith("troque_"):
            raise ValueError("JWT_SECRET deve ter pelo menos 32 caracteres aleatorios e nao pode ser o valor de exemplo")
        return value
