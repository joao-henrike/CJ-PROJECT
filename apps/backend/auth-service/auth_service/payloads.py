"""Extração tipada e leniente dos corpos de /login e /signup.

Só extrai: campos ausentes, vazios ou de tipo errado viram `None`. As regras
(obrigatoriedade, tamanho, CPF) e suas métricas ficam no serviço, porque a API
conta falhas de validação em `bank_login_attempts_total`/`bank_signups_total`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


def _text(value: object) -> str | None:
    """Texto não vazio, ou `None` (o `!valor` do JS trata `""` como ausente)."""
    return value if isinstance(value, str) and value else None


@dataclass(frozen=True, slots=True)
class LoginData:
    username: str | None
    password: str | None


@dataclass(frozen=True, slots=True)
class SignupData:
    full_name: str | None
    username: str | None
    password: str | None
    document_id: str | None
    document_malformed: bool  # documentId informado, mas não é texto
    email: str | None = None
    phone: str | None = None
    phone_malformed: bool = False


def parse_login_payload(body: Mapping[str, Any]) -> LoginData:
    return LoginData(username=_text(body.get("username")), password=_text(body.get("password")))


def parse_signup_payload(body: Mapping[str, Any]) -> SignupData:
    raw_document = body.get("documentId")
    document_id = _text(raw_document)
    return SignupData(
        full_name=_text(body.get("fullName")),
        username=_text(body.get("username")),
        password=_text(body.get("password")),
        document_id=document_id,
        document_malformed=bool(raw_document) and document_id is None,
        email=_text(body.get("email")),
        phone=_text(body.get("phone")),
        phone_malformed=body.get("phone") not in (None, "") and not isinstance(body.get("phone"), str),
    )
