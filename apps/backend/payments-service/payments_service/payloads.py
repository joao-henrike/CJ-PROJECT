"""Validação do corpo de POST /create."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from aurora_common.validation import as_positive_bigint

MAX_BILLER_NAME_LENGTH = 120


@dataclass(frozen=True, slots=True)
class PaymentCommand:
    biller_name: str
    amount_cents: int


def parse_payment_payload(body: Mapping[str, Any]) -> PaymentCommand | None:
    """`None` quando inválido: `billerName` (texto não vazio) e `amountCents` (inteiro > 0).

    O limite de tamanho de `billerName` é novo: o valor é repetido na resposta e
    gravado nos logs, então não deve ser ilimitado.
    """
    biller_name = body.get("billerName")
    amount_cents = as_positive_bigint(body.get("amountCents"))
    if (
        not isinstance(biller_name, str)
        or not biller_name.strip()
        or len(biller_name) > MAX_BILLER_NAME_LENGTH
        or amount_cents is None
    ):
        return None
    return PaymentCommand(biller_name=biller_name.strip(), amount_cents=amount_cents)
