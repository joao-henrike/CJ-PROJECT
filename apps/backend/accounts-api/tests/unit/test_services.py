"""Regras de negócio do accounts-api, exercitadas sem banco (repositório em memória)."""

import asyncio
import unittest

from aurora_common.errors import AppError
from accounts_api.payloads import TransferCommand
from accounts_api.services import AccountsService
from tests.unit.fakes import BILLERS, FakeDatabase, FakeRepository, Ledger, RecordingMetrics


class ServiceTestCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.ledger = Ledger()
        self.metrics = RecordingMetrics()
        self.service = AccountsService(FakeDatabase(self.ledger), self.metrics, billers_account_number=BILLERS)
        self._key_seq = 0

    async def transfer(self, customer_id: int, dest: str, amount: int, *, idempotency_key: str | None = None):
        self._key_seq += 1
        key = idempotency_key or f"test-key-{self._key_seq}"
        return await self.service.transfer(
            customer_id,
            TransferCommand(dest, amount),
            idempotency_key=key,
        )

    async def failure_of(self, awaitable) -> AppError:
        with self.assertRaises(AppError) as ctx:
            await awaitable
        return ctx.exception


class BalanceAndProfileTests(ServiceTestCase):
    async def test_saldo_do_titular(self) -> None:
        account = await self.service.get_balance(2)
        self.assertEqual(
            (account.id, account.account_number, account.balance_cents, account.status),
            (2, "00002-2", 250_000, "active"),
        )

    async def test_titular_sem_conta_recebe_404(self) -> None:
        error = await self.failure_of(self.service.get_balance(99))
        self.assertEqual((error.status_code, error.message), (404, "conta nao encontrada"))

    async def test_falha_de_banco_vira_500_sem_vazar_detalhe(self) -> None:
        self.ledger.fail_on = "find_account_by_customer"
        with self.assertLogs("aurora", level="ERROR") as logs:
            error = await self.failure_of(self.service.get_balance(2))
        self.assertEqual((error.status_code, error.message), (500, "erro interno"))
        self.assertEqual(logs.records[0].event, "balance_query_error")
        self.assertIn("falha injetada", logs.records[0].fields["error"])

    async def test_perfil_com_chaves_pix_ordenadas(self) -> None:
        view = await self.service.get_profile(2)
        self.assertEqual(view.profile.full_name, "Cliente Teste Dois")
        self.assertEqual(
            [(k.type, k.value) for k in view.pix_keys], [("cpf", "000.000.002-02"), ("email", "cliente2@aurora.test")]
        )

    async def test_perfil_inexistente(self) -> None:
        error = await self.failure_of(self.service.get_profile(99))
        self.assertEqual((error.status_code, error.message), (404, "titular nao encontrado"))

    async def test_perfil_loga_evento_proprio_em_falha(self) -> None:
        self.ledger.fail_on = "find_profile"
        with self.assertLogs("aurora", level="ERROR") as logs:
            await self.failure_of(self.service.get_profile(2))
        self.assertEqual(logs.records[0].event, "profile_query_error")


class StatementTests(ServiceTestCase):
    async def asyncSetUp(self) -> None:
        await self.transfer(1, "00002-2", 1000)  # #1 transfer
        await self.transfer(1, BILLERS, 500)  # #2 payment
        await self.transfer(2, "cliente1@aurora.test", 300)  # #3 transfer de volta (via Pix)
        with self.assertRaises(AppError):  # #4 falha por saldo insuficiente (422)
            await self.transfer(4, "00001-1", 99_999_999_00)

    async def test_direcao_contraparte_e_ordem_mais_recente_primeiro(self) -> None:
        statement = await self.service.get_statement(1, limit=25, offset=0, kind=None)
        self.assertEqual(statement.total, 4)
        self.assertEqual([i.id for i in statement.items], [4, 3, 2, 1])
        by_id = {i.id: i for i in statement.items}
        self.assertEqual((by_id[1].direction, by_id[1].counterparty), ("out", "00002-2"))
        self.assertEqual((by_id[2].direction, by_id[2].counterparty, by_id[2].kind), ("out", BILLERS, "payment"))
        self.assertEqual((by_id[3].direction, by_id[3].counterparty), ("in", "00002-2"))

    async def test_filtro_por_tipo_e_total_coerente(self) -> None:
        statement = await self.service.get_statement(1, limit=25, offset=0, kind="payment")
        self.assertEqual((statement.total, [i.kind for i in statement.items]), (1, ["payment"]))

    async def test_paginacao(self) -> None:
        page = await self.service.get_statement(1, limit=2, offset=1, kind=None)
        self.assertEqual((page.total, page.limit, page.offset, [i.id for i in page.items]), (4, 2, 1, [3, 2]))

    async def test_tentativa_falha_aparece_para_o_destinatario_como_entrada(self) -> None:
        """Comportamento herdado do Node: a falha por saldo também entra no extrato do destino."""
        statement = await self.service.get_statement(1, limit=25, offset=0, kind=None)
        failed = next(i for i in statement.items if i.status == "failed")
        self.assertEqual(
            (failed.direction, failed.failure_reason, failed.counterparty), ("in", "saldo_insuficiente", "00004-4")
        )

    async def test_extrato_so_contem_transacoes_do_titular(self) -> None:
        statement = await self.service.get_statement(3, limit=25, offset=0, kind=None)
        self.assertEqual((statement.total, statement.items), (0, []))

    async def test_titular_sem_conta(self) -> None:
        error = await self.failure_of(self.service.get_statement(99, limit=25, offset=0, kind=None))
        self.assertEqual(error.status_code, 404)


class LookupAndReceiptTests(ServiceTestCase):
    async def test_lookup_por_numero_de_conta_mascara_o_nome(self) -> None:
        view = await self.service.lookup("00002-2")
        self.assertEqual(
            (view.account_number, view.holder_name, view.status), ("00002-2", "Cliente T**** D***", "active")
        )

    async def test_lookup_por_chave_pix_email_e_cpf(self) -> None:
        for key in ("cliente2@aurora.test", "000.000.002-02"):
            with self.subTest(key=key):
                self.assertEqual((await self.service.lookup(key)).account_number, "00002-2")

    async def test_lookup_da_conta_de_billers(self) -> None:
        self.assertEqual((await self.service.lookup(BILLERS)).holder_name, "Pagamento de contas")

    async def test_lookup_inexistente(self) -> None:
        error = await self.failure_of(self.service.lookup("nao-existe"))
        self.assertEqual((error.status_code, error.message), (404, "conta nao encontrada"))

    async def test_comprovante_visto_por_cada_lado(self) -> None:
        receipt = await self.transfer(1, "00002-2", 1234)
        sender = await self.service.get_receipt(1, receipt.transaction_id)
        recipient = await self.service.get_receipt(2, receipt.transaction_id)
        self.assertEqual((sender.direction, recipient.direction), ("out", "in"))
        self.assertEqual(sender.amount_cents, 1234)
        self.assertEqual((sender.sender.account_number, sender.sender.holder_name), ("00001-1", "Cliente T**** U*"))
        self.assertEqual(sender.recipient.holder_name, "Cliente T**** D***")

    async def test_comprovante_de_pagamento_mostra_rotulo_de_billers(self) -> None:
        receipt = await self.transfer(1, BILLERS, 500)
        view = await self.service.get_receipt(1, receipt.transaction_id)
        self.assertEqual((view.kind, view.recipient.holder_name), ("payment", "Pagamento de contas"))

    async def test_comprovante_de_terceiro_e_identico_a_inexistente(self) -> None:
        """404 (e não 403) de propósito: não revela que a transação existe."""
        receipt = await self.transfer(1, "00002-2", 100)
        alheio = await self.failure_of(self.service.get_receipt(3, receipt.transaction_id))
        inexistente = await self.failure_of(self.service.get_receipt(3, 999_999))
        self.assertEqual((alheio.status_code, alheio.message), (404, "transacao nao encontrada"))
        self.assertEqual((alheio.status_code, alheio.message), (inexistente.status_code, inexistente.message))


class AccountStatusTests(ServiceTestCase):
    async def test_conta_de_origem_bloqueada_nao_pode_movimentar(self) -> None:
        self.ledger.accounts[1]["status"] = "blocked"

        with self.assertLogs("aurora", level="WARNING") as logs:
            error = await self.failure_of(self.transfer(1, "00002-2", 100))

        self.assertEqual((error.status_code, error.message), (409, "conta indisponivel para movimentacao"))
        self.assertEqual(
            (self.ledger.accounts[1]["balance"], self.ledger.accounts[2]["balance"]),
            (500_000, 250_000),
        )
        self.assertEqual(self.ledger.transactions, [])
        self.assertEqual(self.metrics.transfers, ["failed"])
        self.assertEqual(logs.records[0].fields["reason"], "conta_indisponivel")
        self.assertEqual(logs.records[0].fields["accountRole"], "origem")
        self.assertEqual(logs.records[0].fields["accountStatus"], "blocked")

    async def test_conta_de_destino_inativa_nao_pode_receber(self) -> None:
        self.ledger.accounts[2]["status"] = "inactive"

        with self.assertLogs("aurora", level="WARNING") as logs:
            error = await self.failure_of(self.transfer(1, "00002-2", 100))

        self.assertEqual((error.status_code, error.message), (409, "conta indisponivel para movimentacao"))
        self.assertEqual(
            (self.ledger.accounts[1]["balance"], self.ledger.accounts[2]["balance"]),
            (500_000, 250_000),
        )
        self.assertEqual(self.ledger.transactions, [])
        self.assertEqual(self.metrics.transfers, ["failed"])
        self.assertEqual(logs.records[0].fields["reason"], "conta_indisponivel")
        self.assertEqual(logs.records[0].fields["accountRole"], "destino")
        self.assertEqual(logs.records[0].fields["accountStatus"], "inactive")


class TransferTests(ServiceTestCase):
    async def test_sucesso_move_o_dinheiro_e_registra_a_transacao(self) -> None:
        with self.assertLogs("aurora", level="INFO") as logs:
            receipt = await self.transfer(1, "00002-2", 10_000)
        self.assertEqual(receipt.amount_cents, 10_000)
        self.assertEqual((self.ledger.accounts[1]["balance"], self.ledger.accounts[2]["balance"]), (490_000, 260_000))
        self.assertEqual(self.ledger.transactions[0]["kind"], "transfer")
        self.assertEqual(self.metrics.transfers, ["success"])
        record = logs.records[-1]
        self.assertEqual(record.event, "transfer_attempt")
        self.assertEqual(
            record.fields,
            {
                "customerId": 1,
                "sourceAccountId": 1,
                "destAccountId": 2,
                "amountCents": 10_000,
                "result": "success",
                "transactionId": receipt.transaction_id,
            },
        )

    async def test_pagamento_e_uma_transferencia_para_a_conta_de_billers(self) -> None:
        await self.transfer(2, BILLERS, 1500)
        self.assertEqual(self.ledger.transactions[0]["kind"], "payment")
        self.assertEqual(self.ledger.accounts[6]["balance"], 1500)

    async def test_destino_por_chave_pix_resolve_para_a_mesma_conta(self) -> None:
        await self.transfer(1, "cliente2@aurora.test", 700)
        self.assertEqual(self.ledger.accounts[2]["balance"], 250_700)

    async def test_tipo_derivado_do_numero_de_conta_resolvido(self) -> None:
        self.ledger.pix_keys.append((6, "random", "chave-dos-billers"))
        await self.transfer(1, "chave-dos-billers", 100)
        self.assertEqual(self.ledger.transactions[0]["kind"], "payment")

    async def test_saldo_insuficiente_registra_falha_e_nao_move_dinheiro(self) -> None:
        before = self.ledger.total_money()
        with self.assertLogs("aurora", level="WARNING") as logs:
            error = await self.failure_of(self.transfer(4, "00001-1", 75_001))
        self.assertEqual((error.status_code, error.message), (422, "saldo insuficiente"))
        self.assertEqual((self.ledger.accounts[4]["balance"], self.ledger.accounts[1]["balance"]), (75_000, 500_000))
        self.assertEqual(self.ledger.total_money(), before)
        (tx,) = self.ledger.transactions
        self.assertEqual((tx["status"], tx["failure_reason"], tx["kind"]), ("failed", "saldo_insuficiente", "transfer"))
        self.assertEqual(self.metrics.transfers, ["failed"])
        self.assertEqual(logs.records[0].levelname, "WARNING")
        self.assertEqual(
            logs.records[0].fields,
            {
                "customerId": 4,
                "sourceAccountId": 4,
                "destIdentifier": "00001-1",
                "amountCents": 75_001,
                "result": "failed",
                "reason": "saldo_insuficiente",
            },
        )

    async def test_pode_transferir_exatamente_o_saldo(self) -> None:
        await self.transfer(4, "00001-1", 75_000)
        self.assertEqual(self.ledger.accounts[4]["balance"], 0)

    async def test_destino_inexistente(self) -> None:
        with self.assertLogs("aurora", level="INFO") as logs:
            error = await self.failure_of(self.transfer(1, "99999-9", 100))
        self.assertEqual((error.status_code, error.message), (404, "conta de origem ou destino nao encontrada"))
        self.assertEqual(self.ledger.transactions, [])
        self.assertEqual(self.metrics.transfers, ["failed"])
        self.assertEqual(
            logs.records[0].fields,
            {
                "customerId": 1,
                "destIdentifier": "99999-9",
                "amountCents": 100,
                "result": "failed",
                "reason": "conta_nao_encontrada",
            },
        )
        self.assertEqual(logs.records[0].levelname, "INFO")

    async def test_titular_sem_conta_de_origem(self) -> None:
        error = await self.failure_of(self.transfer(99, "00001-1", 100))
        self.assertEqual((error.status_code, error.message), (404, "conta de origem ou destino nao encontrada"))

    async def test_mesma_conta_por_numero_ou_por_chave_pix(self) -> None:
        for dest in ("00001-1", "cliente1@aurora.test"):
            with self.subTest(dest=dest):
                error = await self.failure_of(self.transfer(1, dest, 100))
                self.assertEqual(
                    (error.status_code, error.message), (400, "conta de origem e destino nao podem ser iguais")
                )
        self.assertEqual((self.ledger.transactions, self.metrics.transfers), ([], ["failed", "failed"]))

    async def test_mesma_conta_nao_gera_log_de_tentativa(self) -> None:
        with self.assertNoLogs("aurora", level="INFO"):
            await self.failure_of(self.transfer(1, "00001-1", 100))

    async def test_payload_invalido_conta_falha_e_loga(self) -> None:
        with self.assertLogs("aurora", level="INFO") as logs:
            error = self.service.reject_invalid_payload(1)
        self.assertEqual(
            (error.status_code, error.message),
            (400, "destIdentifier e amountCents (inteiro positivo, em centavos) sao obrigatorios"),
        )
        self.assertEqual(self.metrics.transfers, ["failed"])
        self.assertEqual(logs.records[0].fields, {"customerId": 1, "result": "failed", "reason": "payload_invalido"})

    async def test_falha_no_meio_desfaz_tudo_e_vira_500(self) -> None:
        for broken in ("credit", "insert_transaction"):
            with self.subTest(broken=broken):
                self.setUp()
                self.ledger.fail_on = broken
                before = {i: a["balance"] for i, a in self.ledger.accounts.items()}
                with self.assertLogs("aurora", level="ERROR") as logs:
                    error = await self.failure_of(self.transfer(1, "00002-2", 500))
                self.assertEqual((error.status_code, error.message), (500, "erro interno"))
                self.assertEqual({i: a["balance"] for i, a in self.ledger.accounts.items()}, before)  # rollback
                self.assertEqual(self.ledger.transactions, [])
                self.assertEqual(self.metrics.transfers, ["failed"])
                self.assertEqual((logs.records[0].event, logs.records[0].fields["customerId"]), ("transfer_error", 1))
                self.assertNotIn("falha injetada", error.message)


class IdempotencyTests(ServiceTestCase):
    async def test_mesma_chave_retorna_o_mesmo_resultado_sem_repetir_debito(self) -> None:
        before = self.ledger.accounts[1]["balance"]
        first = await self.transfer(1, "00002-2", 100, idempotency_key="same-key")
        second = await self.transfer(1, "00002-2", 100, idempotency_key="same-key")

        self.assertEqual(first, second)
        self.assertEqual(self.ledger.accounts[1]["balance"], before - 100)
        self.assertEqual(len(self.ledger.transactions), 1)
        self.assertEqual(self.metrics.transfers, ["success"])

    async def test_mesma_chave_com_payload_diferente_e_rejeitada(self) -> None:
        await self.transfer(1, "00002-2", 100, idempotency_key="same-key")

        error = await self.failure_of(self.transfer(1, "00002-2", 200, idempotency_key="same-key"))

        self.assertEqual(
            (error.status_code, error.message),
            (422, "Idempotency-Key ja utilizada com outra operacao"),
        )
        self.assertEqual(len(self.ledger.transactions), 1)
        self.assertEqual(self.ledger.accounts[1]["balance"], 499_900)
        self.assertEqual(self.metrics.transfers, ["success"])

    async def test_duas_requisicoes_concorrentes_com_a_mesma_chave_resultam_em_uma_operacao(self) -> None:
        results = await asyncio.gather(
            self.transfer(1, "00002-2", 100, idempotency_key="same-key"),
            self.transfer(1, "00002-2", 100, idempotency_key="same-key"),
        )

        self.assertEqual(results[0], results[1])
        self.assertEqual(len(self.ledger.transactions), 1)
        self.assertEqual(self.ledger.accounts[1]["balance"], 499_900)
        self.assertEqual(self.metrics.transfers, ["success"])


class ConcurrencyTests(ServiceTestCase):
    async def test_duas_transferencias_simultaneas_que_estouram_o_saldo_so_uma_passa(self) -> None:
        """Mesmo cenário do teste de concorrência do Node: a trava da linha serializa as duas."""
        amount = int(75_000 * 0.7)
        results = await asyncio.gather(
            self.transfer(4, "00001-1", amount), self.transfer(4, "00002-2", amount), return_exceptions=True
        )
        failures = [r for r in results if isinstance(r, AppError)]
        self.assertEqual(len(failures), 1)
        self.assertEqual((failures[0].status_code, failures[0].message), (422, "saldo insuficiente"))
        self.assertEqual(self.ledger.accounts[4]["balance"], 75_000 - amount)
        self.assertGreaterEqual(self.ledger.accounts[4]["balance"], 0)

    async def test_transferencias_cruzadas_nao_geram_deadlock(self) -> None:
        """A->B e B->A ao mesmo tempo: no Node (origem e depois destino) podiam travar uma na outra."""
        before = self.ledger.total_money()
        jobs = []
        for _ in range(10):
            jobs.append(self.transfer(1, "00002-2", 100))
            jobs.append(self.transfer(2, "00001-1", 50))
        results = await asyncio.wait_for(asyncio.gather(*jobs, return_exceptions=True), timeout=5)
        self.assertEqual([r for r in results if isinstance(r, Exception)], [])
        self.assertEqual(self.ledger.total_money(), before)
        self.assertEqual(self.ledger.accounts[1]["balance"], 500_000 - 10 * 100 + 10 * 50)
        self.assertEqual(self.ledger.accounts[2]["balance"], 250_000 + 10 * 100 - 10 * 50)

    async def test_controle_a_ordem_ingenua_origem_destino_trava_no_mesmo_banco_falso(self) -> None:
        """Prova que o teste acima DETECTA deadlock: travando origem->destino ele realmente acontece."""

        async def naive(first: int, second: int, name: str) -> None:
            repo = FakeRepository(self.ledger, name)
            async with repo.transaction():
                await repo.lock_account(first)
                await repo.lock_account(second)

        with self.assertRaises(asyncio.TimeoutError):
            await asyncio.wait_for(asyncio.gather(naive(1, 2, "a"), naive(2, 1, "b")), timeout=0.3)

    async def test_contas_sao_sempre_travadas_em_ordem_crescente_de_id(self) -> None:
        await self.transfer(4, "00001-1", 100)  # origem (4) > destino (1)
        await self.transfer(1, "00004-4", 100)  # origem (1) < destino (4)
        locked_ids = [account_id for _, account_id in self.ledger.lock_events]
        self.assertEqual(locked_ids, [1, 4, 1, 4])


if __name__ == "__main__":
    unittest.main()
