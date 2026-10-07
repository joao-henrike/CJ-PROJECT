"""Hash de senhas com bcrypt (custo 10, como no Node), fora do loop de eventos."""

import asyncio
import secrets

import bcrypt

from auth_service.errors import InvalidPasswordError

BCRYPT_ROUNDS = 10
# O bcrypt só considera os primeiros 72 bytes. O bcryptjs truncava em silêncio e o
# `bcrypt>=5` passou a lançar erro; truncar aqui mantém as senhas já cadastradas válidas.
_MAX_PASSWORD_BYTES = 72


def _password_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:_MAX_PASSWORD_BYTES]


class BcryptPasswordHasher:
    """Implementa `PasswordHasher`. Os hashes `$2a$` do Node continuam verificando normalmente."""

    def __init__(self, rounds: int = BCRYPT_ROUNDS) -> None:
        self._rounds = rounds
        # Hash descartável de mesmo custo, usado quando o usuário não existe (tempo constante).
        self._decoy_hash = bcrypt.hashpw(secrets.token_hex(16).encode(), bcrypt.gensalt(rounds))

    async def hash(self, password: str) -> str:
        return await asyncio.to_thread(self._hash, password)

    async def verify(self, password: str, password_hash: str | None) -> bool:
        return await asyncio.to_thread(self._verify, password, password_hash)

    def _hash(self, password: str) -> str:
        try:
            return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt(self._rounds)).decode("ascii")
        except ValueError as exc:  # ex.: byte nulo na senha
            raise InvalidPasswordError(str(exc)) from exc

    def _verify(self, password: str, password_hash: str | None) -> bool:
        target = password_hash.encode("utf-8") if password_hash else self._decoy_hash
        try:
            matches = bcrypt.checkpw(_password_bytes(password), target)
        except ValueError:  # hash armazenado malformado ou senha inválida para o algoritmo
            return False
        return matches and password_hash is not None
