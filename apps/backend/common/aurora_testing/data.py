"""Dados únicos por execução: deixam os testes de integração reexecutáveis no mesmo banco."""

import random
import secrets


def unique_username(prefix: str = "teste") -> str:
    """Cabe em `users.username` (60) e não colide nem em chamadas simultâneas."""
    return f"{prefix}_{secrets.token_hex(8)}"


def _check_digit(digits: list[int]) -> int:
    weights = range(len(digits) + 1, 1, -1)
    remainder = sum(d * w for d, w in zip(digits, weights, strict=True)) % 11
    return 0 if remainder < 2 else 11 - remainder


def unique_cpf() -> str:
    """CPF fictício VÁLIDO (dígitos verificadores corretos), formatado, sorteado a cada chamada."""
    while True:
        base = [random.randrange(10) for _ in range(9)]
        if len(set(base)) > 1:  # evita sequências repetidas, que o validador rejeita
            break
    base.append(_check_digit(base))
    base.append(_check_digit(base))
    text = "".join(map(str, base))
    return f"{text[:3]}.{text[3:6]}.{text[6:9]}-{text[9:]}"
