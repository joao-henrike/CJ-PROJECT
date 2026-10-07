"""Regras puras de domínio: classificação de transações e exibição do titular."""

TRANSFER = "transfer"
PAYMENT = "payment"
TRANSACTION_KINDS = (TRANSFER, PAYMENT)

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
