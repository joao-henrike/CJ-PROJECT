"""Validação do corpo de POST /transfers."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from aurora_common.validation import as_positive_bigint


@dataclass(frozen=True, slots=True)
class TransferCommand:
    dest_identifier: str  # número de conta OU chave Pix
    amount_cents: int


def parse_transfer_payload(body: Mapping[str, Any]) -> TransferCommand | None:
    """`None` quando o payload é inválido.

    Regra original: `destIdentifier` não vazio e `amountCents` inteiro > 0.
    Acrescentado: `destIdentifier` precisa ser texto e `amountCents` caber num
    BIGINT — antes, tipos errados ou valores gigantes viravam 404/500 por acidente.
    """
    dest_identifier = body.get("destIdentifier")
    amount_cents = as_positive_bigint(body.get("amountCents"))
    if not isinstance(dest_identifier, str) or not dest_identifier or amount_cents is None:
        return None
    return TransferCommand(dest_identifier=dest_identifier, amount_cents=amount_cents)
