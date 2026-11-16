from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LocalUser:
    id: int
    password_hash: str | None
    customer_id: int
    full_name: str


@dataclass(frozen=True, slots=True)
class GoogleUser:
    id: int
    customer_id: int
    full_name: str


@dataclass(frozen=True, slots=True)
class NewCustomer:
    """Dados para provisionar titular + credencial + conta (signup local ou 1º login Google)."""

    full_name: str
    auth_provider: str  # "local" | "google"
    document_id: str | None = None
    username: str | None = None
    password_hash: str | None = None
    google_sub: str | None = None
    email: str | None = None
    email_verified: bool = False
    phone_e164: str | None = None


@dataclass(frozen=True, slots=True)
class ProvisionedCustomer:
    user_id: int
    customer_id: int
    full_name: str
    account_number: str


@dataclass(frozen=True, slots=True)
class GoogleProfile:
    """Perfil extraído de ID token validado do Google, incluindo estado de verificação do e-mail."""

    sub: str
    email: str | None
    name: str | None
    email_verified: bool = False


@dataclass(frozen=True, slots=True)
class LoginResult:
    token: str
    customer_id: int
    full_name: str


@dataclass(frozen=True, slots=True)
class SignupResult:
    token: str
    customer_id: int
    full_name: str
    account_number: str
