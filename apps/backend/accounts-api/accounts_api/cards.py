"""Casos de uso para cartões virtuais demonstrativos (sem PAN/CVV reais)."""
import secrets

from aurora_common.errors import AppError
from accounts_api.ports import AccountsDatabase
from accounts_api.models import PaymentCard


class CardsService:
    def __init__(self, db: AccountsDatabase, *, biller_account_number: str) -> None:
        self._db = db
        self.biller_account_number = biller_account_number

    async def list_cards(self, customer_id: int) -> list[PaymentCard]:
        async with self._db.repository() as repo:
            return await repo.list_payment_cards(customer_id)

    async def get_card(self, customer_id: int, card_id: int) -> PaymentCard | None:
        async with self._db.repository() as repo:
            return await repo.get_payment_card(customer_id, card_id)

    async def create_card(self, customer_id: int, card_type: str) -> PaymentCard:
        if card_type != "virtual":
            raise AppError(400, "somente cartao virtual demonstrativo pode ser emitido")
        async with self._db.repository() as repo:
            async with repo.transaction():
                account = await repo.find_account_by_customer(customer_id)
                if account is None:
                    raise AppError(404, "conta nao encontrada")
                if account.status != "active":
                    raise AppError(403, "conta bloqueada")
                for _ in range(5):
                    last_four = f"{secrets.randbelow(10000):04d}"
                    card = await repo.insert_payment_card(account.id, "virtual", last_four)
                    if card is not None:
                        return card
        raise AppError(409, "nao foi possivel emitir o cartao demonstrativo")

    async def set_status(self, customer_id: int, card_id: int, status: str) -> PaymentCard:
        if status not in {"active", "frozen"}:
            raise AppError(400, "status deve ser active ou frozen")
        async with self._db.repository() as repo:
            async with repo.transaction():
                card = await repo.set_payment_card_status(customer_id, card_id, status)
        if card is None:
            raise AppError(404, "cartao nao encontrado")
        return card
