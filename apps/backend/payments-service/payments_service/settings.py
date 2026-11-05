from pydantic import Field

from aurora_common.settings import ServiceSettings


class PaymentsSettings(ServiceSettings):
    """Variáveis do payments-service (não acessa banco nem valida JWT)."""

    accounts_api_url: str = "http://accounts-api:3000"
    billers_account_number: str = "BILLERS-0"
    # Antes não havia prazo (o fetch do Node esperava até o gateway desistir): uma
    # dependência travada segurava requisições indefinidamente.
    accounts_api_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
