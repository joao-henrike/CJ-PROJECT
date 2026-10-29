"""API Pix interna do accounts-api: chaves próprias e transferências no ledger existente."""

import re
import secrets

from aurora_common.errors import AppError

from accounts_api.models import ManagedPixKey, TransferReceipt
from accounts_api.payloads import TransferCommand
from accounts_api.ports import AccountsDatabase
from accounts_api.services import AccountsService

ALLOWED_KEY_TYPES = {"cpf", "email", "random", "phone"}


class PixService:
    def __init__(self, db: AccountsDatabase, accounts: AccountsService) -> None:
        self._db = db
        self._accounts = accounts

    async def list_keys(self, customer_id: int) -> list[ManagedPixKey]:
        async with self._db.repository() as repo:
            account = await repo.find_account_by_customer(customer_id)
            if account is None:
                raise AppError(404, "conta nao encontrada")
            return await repo.list_managed_pix_keys(account.id)

    async def create_key(self, customer_id: int, key_type: str) -> tuple[ManagedPixKey, bool]:
        if key_type not in ALLOWED_KEY_TYPES:
            raise AppError(400, "keyType deve ser cpf, email, random ou phone")

        async with self._db.repository() as repo:
            account = await repo.find_account_by_customer(customer_id)
            if account is None:
                raise AppError(404, "conta nao encontrada")
            if account.status != "active":
                raise AppError(403, "conta bloqueada")

            async with repo.transaction():
                material = await repo.get_pix_key_material(customer_id)
                if key_type == "email":
                    email = material.verified_email if material else None
                    if not email:
                        raise AppError(400, "e-mail verificado do Google indisponivel")
                    key_value = email.strip().lower()
                    existing = await repo.find_pix_key_by_type(account.id, key_type)
                    if existing and existing.value == key_value:
                        return existing, False
                    if existing:
                        await repo.delete_pix_key(account.id, existing.id)
                elif key_type == "cpf":
                    existing = await repo.find_pix_key_by_type(account.id, key_type)
                    if existing is not None:
                        return existing, False
                    key_value = re.sub(r"[^0-9]", "", material.document_id or "") if material else ""
                    if len(key_value) != 11:
                        raise AppError(400, "CPF nao cadastrado para esta conta")
                elif key_type == "phone":
                    if not material or not material.phone_e164 or not material.phone_verified:
                        raise AppError(400, "verifique o telefone antes de cadastra-lo como chave Pix")
                    key_value = material.phone_e164
                    existing = await repo.find_pix_key_by_type(account.id, key_type)
                    if existing and existing.value == key_value:
                        return existing, False
                    if existing:
                        await repo.delete_pix_key(account.id, existing.id)
                else:
                    key_value = ""

                attempts = 3 if key_type == "random" else 1
                for _ in range(attempts):
                    value = secrets.token_urlsafe(24) if key_type == "random" else key_value
                    created = await repo.insert_managed_pix_key(account.id, key_type, value)
                    if created is not None:
                        return created, True
                    if key_type in {"cpf", "email", "phone"}:
                        existing = await repo.find_pix_key_by_type(account.id, key_type)
                        if existing is not None and existing.value == key_value:
                            return existing, False

                raise AppError(409, "chave Pix ja cadastrada")

    async def delete_key(self, customer_id: int, key_id: int) -> None:
        async with self._db.repository() as repo:
            account = await repo.find_account_by_customer(customer_id)
            if account is None:
                raise AppError(404, "conta nao encontrada")
            if not await repo.delete_pix_key(account.id, key_id):
                raise AppError(404, "chave Pix nao encontrada")

    async def transfer(self, customer_id: int, command: TransferCommand) -> TransferReceipt:
        # Esta rota aceita só chaves cadastradas, nunca número de conta.
        async with self._db.repository() as repo:
            destination = await repo.lookup_pix_key(command.dest_identifier)
        if destination is None:
            raise AppError(404, "chave Pix nao encontrada")

        # Usa o número de conta resolvido, mantendo a execução no ledger atômico existente.
        return await self._accounts.transfer(
            customer_id,
            TransferCommand(
                dest_identifier=destination.account_number,
                amount_cents=command.amount_cents,
                idempotency_key=command.idempotency_key,
            ),
        )
