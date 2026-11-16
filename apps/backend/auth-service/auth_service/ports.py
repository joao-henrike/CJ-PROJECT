"""Contratos que o `AuthService` exige (implementados por Postgres, bcrypt, Google e Prometheus)."""

from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol

from auth_service.models import GoogleProfile, GoogleUser, LocalUser


class AuthRepository(Protocol):
    def transaction(self) -> AbstractAsyncContextManager[Any]: ...

    async def find_local_user(self, username: str) -> LocalUser | None: ...
    async def find_google_user(self, google_sub: str) -> GoogleUser | None: ...
    async def username_exists(self, username: str) -> bool: ...
    async def document_exists(self, document_id: str) -> bool: ...
    async def email_exists(self, email: str) -> bool: ...

    async def insert_customer(
        self, full_name: str, document_id: str | None,
        contact_email: str | None = None, phone_e164: str | None = None,
    ) -> int:
        """Levanta `DuplicateDocumentError` se o documento já existir."""

    async def insert_user(
        self,
        *,
        customer_id: int,
        username: str | None,
        password_hash: str | None,
        auth_provider: str,
        google_sub: str | None,
        email: str | None,
        email_verified: bool = False,
    ) -> int:
        """Levanta `DuplicateUsernameError` se o username já existir."""

    async def next_account_sequence(self) -> int: ...
    async def insert_account(self, customer_id: int, account_number: str) -> int: ...
    async def insert_pix_key(self, account_id: int, key_type: str, key_value: str) -> None: ...
    async def update_google_email(self, google_sub: str, email: str | None, email_verified: bool) -> None: ...
    async def create_session(
        self, *, session_id: str, user_id: int, customer_id: int, username: str | None,
        device_label: str, user_agent: str | None, ip_address: str | None,
    ) -> None: ...
    async def record_access_event(
        self, *, user_id: int | None, customer_id: int | None, username: str | None,
        event_type: str, success: bool, ip_address: str | None, user_agent: str | None,
        session_id: str | None = None,
    ) -> None: ...
    async def update_local_password(self, username: str, expected_hash: str, new_hash: str) -> bool: ...


class AuthDatabase(Protocol):
    def repository(self) -> AbstractAsyncContextManager[AuthRepository]: ...


class PasswordHasher(Protocol):
    async def hash(self, password: str) -> str:
        """Levanta `InvalidPasswordError` para senhas que o algoritmo não aceita."""

    async def verify(self, password: str, password_hash: str | None) -> bool:
        """Compara em tempo ~constante: sem hash (usuário inexistente) ainda paga o custo do bcrypt."""


class GoogleIdentityProvider(Protocol):
    def authorization_url(self, state: str) -> str: ...

    async def fetch_profile(self, code: str) -> GoogleProfile:
        """Troca o `code` por tokens e devolve a identidade verificada do ID token."""


class AuthMetrics(Protocol):
    def login_attempt(self, result: str) -> None:
        """`result`: "success" | "failure"."""

    def signup(self, provider: str, result: str) -> None:
        """`provider`: "local" | "google"; `result`: "success" | "failure"."""
