"""Dublês em memória para exercitar o `AuthService` sem Postgres, bcrypt ou Google."""

from contextlib import asynccontextmanager
import re
from typing import Any

from auth_service.errors import DuplicateDocumentError, DuplicateUsernameError, InvalidPasswordError
from auth_service.models import GoogleProfile, GoogleUser, LocalUser


class Store:
    """O "banco": mesmas unicidades do schema real (username e document_id)."""

    def __init__(self) -> None:
        self.customers: dict[int, dict[str, Any]] = {}
        self.users: dict[int, dict[str, Any]] = {}
        self.challenges: dict[str, dict[str, Any]] = {}
        self.accounts: list[dict[str, Any]] = []
        self.pix_keys: list[dict[str, Any]] = []
        self.sessions: list[dict[str, Any]] = []
        self.access_events: list[dict[str, Any]] = []
        self.sequence = 5            # o seed termina em 5; o próximo nextval é 6
        self.fail_on: str | None = None   # método do repositório que deve falhar
        self.force_duplicate: str | None = None  # "username" | "document": simula corrida no INSERT
        self.opened_repositories = 0


class FakeRepository:
    def __init__(self, store: Store) -> None:
        self.store = store

    @asynccontextmanager
    async def transaction(self):
        snapshot = (dict(self.store.customers), dict(self.store.users), list(self.store.accounts), list(self.store.pix_keys),
                    list(self.store.sessions), list(self.store.access_events),
                    {key: dict(value) for key, value in self.store.challenges.items()})
        try:
            yield None
        except BaseException:
            (self.store.customers, self.store.users, self.store.accounts, self.store.pix_keys,
             self.store.sessions, self.store.access_events, self.store.challenges) = snapshot  # rollback
            raise

    def _maybe_fail(self, method: str) -> None:
        if self.store.fail_on == method:
            raise RuntimeError(f"falha injetada em {method}")

    async def find_local_user(self, username: str) -> LocalUser | None:
        self._maybe_fail("find_local_user")
        for user_id, user in self.store.users.items():
            if user["username"] == username and user["auth_provider"] == "local":
                customer = self.store.customers[user["customer_id"]]
                return LocalUser(user_id, user["password_hash"], user["customer_id"], customer["full_name"])
        return None

    async def find_google_user(self, google_sub: str) -> GoogleUser | None:
        for user_id, user in self.store.users.items():
            if user["google_sub"] == google_sub:
                return GoogleUser(user_id, user["customer_id"], self.store.customers[user["customer_id"]]["full_name"])
        return None

    async def username_exists(self, username: str) -> bool:
        return any(u["username"] == username for u in self.store.users.values())

    async def document_exists(self, document_id: str) -> bool:
        return any(
            c["document_id"] is not None and re.sub(r"\D", "", c["document_id"]) == document_id
            for c in self.store.customers.values()
        )

    async def email_exists(self, email: str) -> bool:
        return any(user["email"] == email for user in self.store.users.values())

    async def insert_customer(
        self, full_name: str, document_id: str | None,
        contact_email: str | None = None, phone_e164: str | None = None,
    ) -> int:
        self._maybe_fail("insert_customer")
        if document_id is not None and (
            self.store.force_duplicate == "document" or self.document_taken(document_id)
        ):
            raise DuplicateDocumentError(document_id)
        customer_id = len(self.store.customers) + 100
        self.store.customers[customer_id] = {"full_name": full_name, "document_id": document_id,
                                             "contact_email": contact_email, "phone_e164": phone_e164}
        return customer_id

    def document_taken(self, document_id: str) -> bool:
        return any(
            c["document_id"] is not None and re.sub(r"\D", "", c["document_id"]) == document_id
            for c in self.store.customers.values()
        )

    async def insert_user(self, *, customer_id: int, username: str | None, password_hash: str | None,
                          auth_provider: str, google_sub: str | None, email: str | None,
                          email_verified: bool = False) -> int:
        if username is not None and (
            self.store.force_duplicate == "username" or any(u["username"] == username for u in self.store.users.values())
        ):
            raise DuplicateUsernameError(username)
        user_id = len(self.store.users) + 500
        self.store.users[user_id] = {"customer_id": customer_id, "username": username, "password_hash": password_hash,
                                     "auth_provider": auth_provider, "google_sub": google_sub, "email": email,
                                     "email_verified": email_verified}
        return user_id

    async def next_account_sequence(self) -> int:
        self.store.sequence += 1
        return self.store.sequence

    async def insert_account(self, customer_id: int, account_number: str) -> int:
        account_id = len(self.store.accounts) + 1
        self.store.accounts.append({"id": account_id, "customer_id": customer_id, "number": account_number, "balance": 0})
        return account_id

    async def insert_pix_key(self, account_id: int, key_type: str, key_value: str) -> None:
        self._maybe_fail("insert_pix_key")
        if any(key["key_value"] == key_value for key in self.store.pix_keys):
            raise DuplicateDocumentError(key_value)
        self.store.pix_keys.append({"account_id": account_id, "key_type": key_type, "key_value": key_value})

    async def create_session(self, *, session_id: str, user_id: int, customer_id: int, username: str | None,
                            device_label: str, user_agent: str | None, ip_address: str | None) -> None:
        self._maybe_fail("create_session")
        self.store.sessions.append({"session_id": session_id, "user_id": user_id, "customer_id": customer_id,
                                    "username": username, "device_label": device_label,
                                    "user_agent": user_agent, "ip_address": ip_address, "revoked": False})

    async def record_access_event(self, *, user_id: int | None, customer_id: int | None, username: str | None,
                                  event_type: str, success: bool, ip_address: str | None,
                                  user_agent: str | None, session_id: str | None = None) -> None:
        self._maybe_fail("record_access_event")
        self.store.access_events.append({"user_id": user_id, "customer_id": customer_id, "username": username,
                                         "event_type": event_type, "success": success, "ip_address": ip_address,
                                         "user_agent": user_agent, "session_id": session_id})

    async def delete_expired_signup_challenges(self) -> None:
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        self.store.challenges = {
            key: row for key, row in self.store.challenges.items() if row["expires_at"] > now
        }

    async def insert_signup_challenge(self, **kwargs) -> None:
        if any(
            row["email"] == kwargs["email"] or row["username"] == kwargs["username"]
            or (kwargs["document_id"] is not None and row["document_id"] == kwargs["document_id"])
            for row in self.store.challenges.values()
        ):
            raise ValueError("duplicate challenge")
        self.store.challenges[kwargs["challenge_id"]] = dict(
            **kwargs, failed_attempts=0, sent_at=__import__("datetime").datetime.utcnow()
        )

    async def find_signup_challenge(self, challenge_id: str, *, for_update: bool = False):
        return self.store.challenges.get(challenge_id)

    async def increment_signup_failures(self, challenge_id: str) -> None:
        self.store.challenges[challenge_id]["failed_attempts"] = min(
            5, self.store.challenges[challenge_id]["failed_attempts"] + 1
        )

    async def reset_signup_code(self, challenge_id: str, code_hmac: str, expires_at) -> None:
        row = self.store.challenges[challenge_id]
        row.update(code_hmac=code_hmac, expires_at=expires_at, failed_attempts=0,
                   sent_at=__import__("datetime").datetime.utcnow())

    async def delete_signup_challenge(self, challenge_id: str) -> None:
        self.store.challenges.pop(challenge_id, None)

    async def update_local_password(self, username: str, expected_hash: str, new_hash: str) -> bool:
        self._maybe_fail("update_local_password")
        for user in self.store.users.values():
            if user["username"] == username and user["auth_provider"] == "local" and user["password_hash"] == expected_hash:
                user["password_hash"] = new_hash
                return True
        return False

    async def update_google_email(self, google_sub: str, email: str | None, email_verified: bool) -> None:
        for user in self.store.users.values():
            if user["google_sub"] == google_sub:
                user["email"] = email if email_verified else None
                user["email_verified"] = email_verified
                if not email_verified or any(
                    key["account_id"] == next((a["id"] for a in self.store.accounts if a["customer_id"] == user["customer_id"]), None)
                    and key["key_type"] == "email" and key["key_value"] != (email or "")
                    for key in self.store.pix_keys
                ):
                    account_ids = {a["id"] for a in self.store.accounts if a["customer_id"] == user["customer_id"]}
                    self.store.pix_keys = [
                        key for key in self.store.pix_keys
                        if not (key["account_id"] in account_ids and key["key_type"] == "email"
                                and (not email_verified or key["key_value"] != email))
                    ]


class FakeDatabase:
    def __init__(self, store: Store) -> None:
        self.store = store

    @asynccontextmanager
    async def repository(self):
        self.store.opened_repositories += 1
        yield FakeRepository(self.store)


class FakeHasher:
    """Hash legível ("hashed:<senha>") que também registra cada verificação."""

    def __init__(self) -> None:
        self.verify_calls: list[tuple[str, str | None]] = []
        self.hash_calls: list[str] = []
        self.reject_passwords: set[str] = set()

    async def hash(self, password: str) -> str:
        if password in self.reject_passwords:
            raise InvalidPasswordError("senha invalida")
        self.hash_calls.append(password)
        return f"hashed:{password}"

    async def verify(self, password: str, password_hash: str | None) -> bool:
        self.verify_calls.append((password, password_hash))
        return password_hash is not None and password_hash == f"hashed:{password}"


class FakeGoogle:
    def __init__(self, profile: GoogleProfile | None = None) -> None:
        self.profile = profile or GoogleProfile(sub="google-sub-1", email="pessoa@gmail.com", name="Pessoa Google", email_verified=True)
        self.error: Exception | None = None
        self.codes: list[str] = []

    def authorization_url(self, state: str) -> str:
        return f"https://accounts.google.com/o/oauth2/v2/auth?state={state}"

    async def fetch_profile(self, code: str) -> GoogleProfile:
        self.codes.append(code)
        if self.error:
            raise self.error
        return self.profile


class RecordingMetrics:
    def __init__(self) -> None:
        self.logins: list[str] = []
        self.signups: list[tuple[str, str]] = []

    def login_attempt(self, result: str) -> None:
        self.logins.append(result)

    def signup(self, provider: str, result: str) -> None:
        self.signups.append((provider, result))
