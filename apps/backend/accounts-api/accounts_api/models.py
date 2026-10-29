"""Tipos de dados trocados entre repositório, serviço e apresentação."""

from dataclasses import dataclass
from datetime import datetime

# ------------------------------------------------------------------ linhas do banco


@dataclass(frozen=True, slots=True)
class AccountSummary:
    id: int
    account_number: str
    balance_cents: int
    status: str


@dataclass(frozen=True, slots=True)
class PixKey:
    type: str
    value: str


@dataclass(frozen=True, slots=True)
class ManagedPixKey:
    id: int
    type: str
    value: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class PaymentCard:
    id: int
    account_id: int
    card_type: str
    brand: str
    last_four: str
    status: str
    created_at: datetime
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class PixKeyMaterial:
    document_id: str | None
    verified_email: str | None
    phone_e164: str | None = None
    phone_verified: bool = False


@dataclass(frozen=True, slots=True)
class Profile:
    customer_id: int
    full_name: str
    document_id: str | None
    customer_since: datetime
    account: AccountSummary


@dataclass(frozen=True, slots=True)
class StatementRow:
    id: int
    kind: str
    status: str
    failure_reason: str | None
    amount_cents: int
    created_at: datetime
    source_account_id: int | None
    source_number: str | None
    dest_number: str | None


@dataclass(frozen=True, slots=True)
class ReceiptRow:
    id: int
    kind: str
    status: str
    failure_reason: str | None
    amount_cents: int
    created_at: datetime
    source_account_id: int | None
    source_number: str | None
    source_name: str | None
    dest_number: str | None
    dest_name: str | None
    biller_name: str | None = None


@dataclass(frozen=True, slots=True)
class LookupRow:
    account_number: str
    status: str
    full_name: str | None


@dataclass(frozen=True, slots=True)
class LockedAccount:
    """Conta lida sob `SELECT ... FOR UPDATE`: estado e saldo são atuais na transação."""

    id: int
    account_number: str
    balance_cents: int
    status: str = "active"
    blocked_balance_cents: int = 0


@dataclass(frozen=True, slots=True)
class IdempotentTransaction:
    id: int
    dest_account_id: int
    amount_cents: int
    status: str
    failure_reason: str | None
    biller_name: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class CreatedTransaction:
    id: int
    created_at: datetime


# ------------------------------------------------------------ visões devolvidas pelo serviço


@dataclass(frozen=True, slots=True)
class ProfileView:
    profile: Profile
    pix_keys: list[PixKey]


@dataclass(frozen=True, slots=True)
class StatementItem:
    id: int
    direction: str  # "out" | "in"
    kind: str
    status: str
    failure_reason: str | None
    amount_cents: int
    counterparty: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Statement:
    total: int
    limit: int
    offset: int
    items: list[StatementItem]


@dataclass(frozen=True, slots=True)
class LookupView:
    account_number: str
    holder_name: str
    status: str


@dataclass(frozen=True, slots=True)
class Party:
    account_number: str | None
    holder_name: str


@dataclass(frozen=True, slots=True)
class ReceiptView:
    id: int
    direction: str
    kind: str
    status: str
    failure_reason: str | None
    amount_cents: int
    created_at: datetime
    sender: Party
    recipient: Party
    biller_name: str | None = None


@dataclass(frozen=True, slots=True)
class TransferReceipt:
    transaction_id: int
    amount_cents: int
    created_at: datetime
