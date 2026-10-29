"""Testes da API Pix sem banco real."""

import unittest

from aurora_common.errors import AppError
from accounts_api.payloads import TransferCommand
from accounts_api.pix import PixService
from accounts_api.services import AccountsService
from tests.unit.fakes import BILLERS, FakeDatabase, Ledger, RecordingMetrics


class PixServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.ledger = Ledger()
        self.db = FakeDatabase(self.ledger)
        self.accounts = AccountsService(self.db, RecordingMetrics(), billers_account_number=BILLERS)
        self.pix = PixService(self.db, self.accounts)

    async def test_lista_apenas_chaves_da_conta_autenticada(self) -> None:
        keys = await self.pix.list_keys(1)
        self.assertEqual({key.type for key in keys}, {"email", "random"})
        self.assertTrue(all(key.value != "000.000.002-02" for key in keys))

    async def test_cria_chave_cpf_canonica_a_partir_do_cadastro(self) -> None:
        key, created = await self.pix.create_key(1, "cpf")
        self.assertTrue(created)
        self.assertEqual((key.type, key.value), ("cpf", "00000000101"))
        same, created_again = await self.pix.create_key(1, "cpf")
        self.assertFalse(created_again)
        self.assertEqual(same.id, key.id)

    async def test_chave_email_exige_email_verificado(self) -> None:
        with self.assertRaises(AppError) as ctx:
            await self.pix.create_key(1, "email")
        self.assertEqual(ctx.exception.status_code, 400)

    async def test_cria_chave_email_apos_verificacao(self) -> None:
        self.ledger.verified_emails[1] = "Cliente@Example.Test"
        key, created = await self.pix.create_key(1, "email")
        self.assertTrue(created)
        self.assertEqual(key.value, "cliente@example.test")

    async def test_chave_random_e_gerada_no_servidor(self) -> None:
        key, created = await self.pix.create_key(1, "random")
        self.assertTrue(created)
        self.assertEqual(key.type, "random")
        self.assertGreaterEqual(len(key.value), 24)

    async def test_chave_telefone_exige_verificacao(self) -> None:
        self.ledger.phones[1] = ("+5511999999999", False)
        with self.assertRaises(AppError) as ctx:
            await self.pix.create_key(1, "phone")
        self.assertEqual(ctx.exception.status_code, 400)

    async def test_cria_chave_telefone_depois_da_verificacao(self) -> None:
        self.ledger.phones[1] = ("+5511999999999", True)
        key, created = await self.pix.create_key(1, "phone")
        self.assertTrue(created)
        self.assertEqual((key.type, key.value), ("phone", "+5511999999999"))
        same, created_again = await self.pix.create_key(1, "phone")
        self.assertFalse(created_again)
        self.assertEqual(same.value, key.value)

    async def test_nao_apaga_chave_pertencente_a_outra_conta(self) -> None:
        with self.assertRaises(AppError) as ctx:
            await self.pix.delete_key(1, 1)
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertTrue(any(owner == 2 for owner, _, _ in self.ledger.pix_keys))

    async def test_apaga_chave_propria(self) -> None:
        key = (await self.pix.list_keys(1))[0]
        await self.pix.delete_key(1, key.id)
        self.assertNotIn(key.value, [k.value for k in await self.pix.list_keys(1)])

    async def test_transferencia_usa_chave_registrada_e_ledger_atomico(self) -> None:
        before = self.ledger.accounts[1]["balance"]
        receipt = await self.pix.transfer(1, TransferCommand("000.000.002-02", 500, idempotency_key="pix-1"))
        self.assertEqual(receipt.amount_cents, 500)
        self.assertEqual(self.ledger.accounts[1]["balance"], before - 500)
        with self.assertRaises(AppError) as ctx:
            await self.pix.transfer(1, TransferCommand("00003-3", 500))
        self.assertEqual(ctx.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
