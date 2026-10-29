"""Conversão das visões do serviço para o JSON da API (mesmos nomes e ordem de campos do Node)."""

from typing import Any

from aurora_common.timefmt import to_js_iso
from accounts_api.models import (
    AccountSummary,
    LookupView,
    ManagedPixKey,
    Party,
    ProfileView,
    PaymentCard,
    ReceiptView,
    Statement,
    TransferReceipt,
)


def _account_json(account: AccountSummary) -> dict[str, Any]:
    return {
        "id": account.id,
        "accountNumber": account.account_number,
        "balanceCents": account.balance_cents,
        "status": account.status,
    }


def balance_json(account: AccountSummary) -> dict[str, Any]:
    return _account_json(account)


def profile_json(view: ProfileView) -> dict[str, Any]:
    profile = view.profile
    return {
        "customerId": profile.customer_id,
        "fullName": profile.full_name,
        "documentId": profile.document_id,
        "customerSince": to_js_iso(profile.customer_since),
        "account": _account_json(profile.account),
        "pixKeys": [{"type": key.type, "value": key.value} for key in view.pix_keys],
    }


def statement_json(statement: Statement) -> dict[str, Any]:
    return {
        "total": statement.total,
        "limit": statement.limit,
        "offset": statement.offset,
        "items": [
            {
                "id": item.id,
                "direction": item.direction,
                "kind": item.kind,
                "status": item.status,
                "failureReason": item.failure_reason,
                "amountCents": item.amount_cents,
                "counterparty": item.counterparty,
                "createdAt": to_js_iso(item.created_at),
            }
            for item in statement.items
        ],
    }


def lookup_json(view: LookupView) -> dict[str, Any]:
    return {"accountNumber": view.account_number, "holderName": view.holder_name, "status": view.status}


def _party_json(party: Party) -> dict[str, Any]:
    return {"accountNumber": party.account_number, "holderName": party.holder_name}


def receipt_json(view: ReceiptView) -> dict[str, Any]:
    return {
        "id": view.id,
        "direction": view.direction,
        "kind": view.kind,
        "status": view.status,
        "failureReason": view.failure_reason,
        "amountCents": view.amount_cents,
        "createdAt": to_js_iso(view.created_at),
        "billerName": view.biller_name,
        "from": _party_json(view.sender),
        "to": _party_json(view.recipient),
    }


def transfer_json(receipt: TransferReceipt) -> dict[str, Any]:
    return {
        "transactionId": receipt.transaction_id,
        "status": "success",
        "amountCents": receipt.amount_cents,
        "createdAt": to_js_iso(receipt.created_at),
    }


def pix_key_json(key: ManagedPixKey) -> dict[str, Any]:
    return {
        "id": key.id,
        "type": key.type,
        "value": key.value,
        "createdAt": to_js_iso(key.created_at),
    }


def payment_card_json(card: PaymentCard) -> dict[str, Any]:
    """Public projection for demo cards: never returns a PAN or CVV."""
    return {
        "id": card.id,
        "cardType": card.card_type,
        "brand": card.brand,
        "last4": card.last_four,
        "status": card.status,
        "createdAt": to_js_iso(card.created_at),
        "expiresAt": to_js_iso(card.expires_at),
    }
