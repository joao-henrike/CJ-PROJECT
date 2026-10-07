from pydantic import SecretStr

from aurora_common.settings import DatabaseSettings


class AccountsSettings(DatabaseSettings):
    """Variáveis do accounts-api (além das de banco e porta herdadas)."""

    jwt_secret: SecretStr
    billers_account_number: str = "BILLERS-0"
