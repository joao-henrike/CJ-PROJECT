"""Hash de senhas com bcrypt (custo 10, como no Node), fora do loop de eventos."""

import asyncio
import re
import secrets

import bcrypt

from auth_service.errors import InvalidPasswordError

BCRYPT_ROUNDS = 10
_MAX_PASSWORD_BYTES = 72
_BCRYPT_HASH_RE = re.compile(r"^\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}$")


def _password_bytes(password: str) -> bytes:
    if chr(0) in password:
        raise InvalidPasswordError("senha invalida")
    return password.encode("utf-8")[:_MAX_PASSWORD_BYTES]


class BcryptPasswordHasher:
    """Implementa o hash de senhas sem bloquear o loop de eventos."""

    def __init__(self, rounds: int = BCRYPT_ROUNDS) -> None:
        self._rounds = rounds
        self._decoy_hash = bcrypt.hashpw(
            secrets.token_hex(16).encode(),
            bcrypt.gensalt(rounds),
        )

    async def hash(self, password: str) -> str:
        return await asyncio.to_thread(self._hash, password)

    async def verify(self, password: str, password_hash: str | None) -> bool:
        return await asyncio.to_thread(self._verify, password, password_hash)

    def _hash(self, password: str) -> str:
        try:
            return bcrypt.hashpw(
                _password_bytes(password),
                bcrypt.gensalt(self._rounds),
            ).decode("ascii")
        except InvalidPasswordError:
            raise
        except ValueError as exc:
            raise InvalidPasswordError(str(exc)) from exc

    def _verify(self, password: str, password_hash: str | None) -> bool:
        try:
            password_bytes = _password_bytes(password)
        except InvalidPasswordError:
            return False

        valid_hash = bool(
            password_hash is not None
            and _BCRYPT_HASH_RE.fullmatch(password_hash)
        )
        target = (
            password_hash.encode("ascii")
            if valid_hash and password_hash is not None
            else self._decoy_hash
        )

        try:
            matches = bcrypt.checkpw(password_bytes, target)
        except (ValueError, RuntimeError):
            return False

        return matches and valid_hash
