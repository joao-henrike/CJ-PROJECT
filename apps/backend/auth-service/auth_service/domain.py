"""Regras puras de domínio do auth-service."""

import re

_NON_ASCII_DIGITS = re.compile(r"\D", re.ASCII)

MIN_PASSWORD_LENGTH = 8


def normalize_cpf(raw: str | None) -> str | None:
    """Retorna CPF canônico com 11 dígitos ASCII; vazio vira None."""
    digits = _NON_ASCII_DIGITS.sub("", raw or "")
    return digits or None


def is_valid_cpf(raw: object) -> bool:
    """Valida CPF pelos dígitos verificadores (módulo 11); aceita máscara ou só dígitos.

    Só dígitos ASCII contam (como o `\\D` do JS): dígitos de outros alfabetos
    são descartados, não convertidos.
    """
    cpf = _NON_ASCII_DIGITS.sub("", str(raw or ""))
    if len(cpf) != 11 or len(set(cpf)) == 1:
        return False
    return _check_digit(cpf[:9]) == int(cpf[9]) and _check_digit(cpf[:10]) == int(cpf[10])


def _check_digit(digits: str) -> int:
    weights = range(len(digits) + 1, 1, -1)
    remainder = sum(int(digit) * weight for digit, weight in zip(digits, weights, strict=True)) % 11
    return 0 if remainder < 2 else 11 - remainder


def format_account_number(sequence_value: int) -> str:
    """`6 -> "00006-6"`: sequência com 5 dígitos + dígito verificador simples (último dígito)."""
    return f"{sequence_value:05d}-{sequence_value % 10}"
