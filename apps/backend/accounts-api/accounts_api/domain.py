"""Regras puras de domínio: classificação de transações, titulares e identificadores Pix."""

import re

TRANSFER = "transfer"
PAYMENT = "payment"
TRANSACTION_KINDS = (TRANSFER, PAYMENT)

def canonical_pix_identifier(identifier: str) -> str | None:
    """Normaliza CPF com máscara para casar com a chave canônica gravada no banco.

    Só aceita dígitos, espaços, ponto e hífen. Números de conta e chaves alfanuméricas
    não são modificados; CPF só é normalizado se o usuário enviou separadores.
    """
    if not re.fullmatch(r"[0-9.\\-\\s]+", identifier) or not any(c in identifier for c in ".- "):
        return None
    digits = re.sub(r"\\D", "", identifier)
    return digits if len(digits) == 11 else None



BILLERS_HOLDER_LABEL = "Pagamento de contas"
SYSTEM_HOLDER_LABEL = "Conta de sistema"


def kind_for(dest_account_number: str, *, billers_account_number: str) -> str:
    """Pagamento se o destino é a conta de billers; transferência nos demais casos.

    Derivado do NÚMERO DE CONTA resolvido, nunca do identificador bruto enviado
    pelo cliente: funciona igual se o destino veio como conta ou como chave Pix.
    """
    return PAYMENT if dest_account_number == billers_account_number else TRANSFER


def mask_name(full_name: str) -> str:
    """Mostra o suficiente para reconhecer o destinatário, sem enumerar clientes.

    "Cliente Teste Um" -> "Cliente T**** U*"
    """
    parts = full_name.strip().split()
    return " ".join(
        word if index == 0 else word[0] + "*" * max(len(word) - 1, 1)
        for index, word in enumerate(parts)
    )


def display_holder(
    account_number: str | None, full_name: str | None, *, billers_account_number: str
) -> str:
    if account_number == billers_account_number:
        return BILLERS_HOLDER_LABEL
    return mask_name(full_name or SYSTEM_HOLDER_LABEL)
