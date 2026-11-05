"""Validação do corpo de POST /transfers."""

from collections.abc import Mapping
from dataclasses import dataclass
import re
from typing import Any

from aurora_common.validation import as_positive_bigint


@dataclass(frozen=True, slots=True)
class TransferCommand:
    dest_identifier: str  # número de conta OU chave Pix
    amount_cents: int
    idempotency_key: str | None = None
    biller_name: str | None = None


def parse_transfer_payload(
    body: Mapping[str, Any], *, idempotency_key: str | None = None
) -> TransferCommand | None:
    """`None` quando o payload é inválido.

    Regra original: `destIdentifier` não vazio e `amountCents` inteiro > 0.
    Acrescentado: `destIdentifier` precisa ser texto e `amountCents` caber num
    BIGINT — antes, tipos errados ou valores gigantes viravam 404/500 por acidente.
    """
    dest_identifier = body.get("destIdentifier")
    amount_cents = as_positive_bigint(body.get("amountCents"))
    biller_name = body.get("billerName")
    key = idempotency_key.strip() if isinstance(idempotency_key, str) else None
    if key and (len(key) > 128 or re.fullmatch(r"[A-Za-z0-9._~-]+", key) is None):
        return None
    if not isinstance(dest_identifier, str) or not dest_identifier or amount_cents is None:
        return None
    if biller_name is not None and (
        not isinstance(biller_name, str) or not biller_name.strip() or len(biller_name) > 120
    ):
        return None
    return TransferCommand(
        dest_identifier=dest_identifier,
        amount_cents=amount_cents,
        idempotency_key=key or None,
        biller_name=biller_name.strip() if isinstance(biller_name, str) else None,
    )
