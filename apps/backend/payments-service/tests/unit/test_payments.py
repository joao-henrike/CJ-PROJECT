"""Regras do payments-service, com um accounts-api falso."""

import unittest
from typing import Any

from aurora_common.errors import AppError
from payments_service.payloads import PaymentCommand, parse_payment_payload
from payments_service.ports import UpstreamResponse
from payments_service.services import PaymentService

AUTH = "Bearer token-do-cliente"
COMMAND = PaymentCommand("Companhia de Água (fictícia)", 4500)
UPSTREAM_OK = {"transactionId": 77, "status": "success", "amountCents": 4500, "createdAt": "2026-09-15T03:29:00.123Z"}


class FakeAccounts:
    def __init__(self, response: UpstreamResponse | None = None, error: Exception | None = None) -> None:
        self.response = response or UpstreamResponse(201, dict(UPSTREAM_OK))
        self.error = error
        self.calls: list[dict[str, Any]] = []

    async def transfer(
        self, *, authorization: str, dest_identifier: str, amount_cents: int,
        idempotency_key: str | None = None, biller_name: str | None = None,
        transaction_totp: str | None = None,
    ) -> UpstreamResponse:
        call = {
            "authorization": authorization, "dest_identifier": dest_identifier, "amount_cents": amount_cents,
            "idempotency_key": idempotency_key, "biller_name": biller_name,
        }
        if transaction_totp:
            call["transaction_totp"] = transaction_totp
        self.calls.append(call)
        if self.error:
            raise self.error
        return self.response


class FakeMetrics:
    def __init__(self) -> None:
        self.payments: list[str] = []

    def payment(self, status: str) -> None:
        self.payments.append(status)


class PaymentServiceTests(unittest.IsolatedAsyncioTestCase):
    def build(self, accounts: FakeAccounts | None = None) -> None:
        self.accounts = accounts or FakeAccounts()
        self.metrics = FakeMetrics()
        self.service = PaymentService(self.accounts, self.metrics, billers_account_number="BILLERS-0")

    def setUp(self) -> None:
        self.build()

    async def failure_of(self, *args) -> AppError:
        with self.assertRaises(AppError) as ctx:
            await self.service.create(*args)
        return ctx.exception

    # ------------------------------------------------------------------ sucesso
    async def test_sucesso_repassa_o_jwt_e_paga_para_a_conta_de_billers(self) -> None:
        with self.assertLogs("aurora", level="INFO") as logs:
            body = await self.service.create(AUTH, COMMAND)
        self.assertEqual(self.accounts.calls, [{"authorization": AUTH, "dest_identifier": "BILLERS-0", "amount_cents": 4500,
                                                   "idempotency_key": None, "biller_name": COMMAND.biller_name}])
        self.assertEqual(list(body), ["transactionId", "status", "amountCents", "createdAt", "billerName"])
        self.assertEqual(body["billerName"], "Companhia de Água (fictícia)")
        self.assertEqual(self.metrics.payments, ["success"])
        self.assertEqual(logs.records[0].event, "payment_attempt")
        self.assertEqual(logs.records[0].fields, {"amountCents": 4500,
                                                  "result": "success", "transactionId": 77})

    async def test_idempotency_key_e_nome_do_beneficiario_sao_repassados(self) -> None:
        await self.service.create(AUTH, COMMAND, idempotency_key="payment-123")
        self.assertEqual(self.accounts.calls[0]["idempotency_key"], "payment-123")
        self.assertEqual(self.accounts.calls[0]["biller_name"], COMMAND.biller_name)

    async def test_codigo_mfa_transacional_e_repassado_ao_accounts_api(self) -> None:
        code = "unit-test-totp"
        await self.service.create(
            AUTH, COMMAND, idempotency_key="payment-123", transaction_totp=code
        )
        self.assertEqual(self.accounts.calls[0]["transaction_totp"], code)
        self.assertEqual(self.accounts.calls[0]["idempotency_key"], "payment-123")

    async def test_authorization_e_repassado_sem_alteracao(self) -> None:
        for header in ("Bearer abc", "bearer   abc", "Foo xyz", "abc"):
            self.build()
            await self.service.create(header, COMMAND)
            self.assertEqual(self.accounts.calls[0]["authorization"], header)

    # ---------------------------------------------------------- ordem das validações
    async def test_sem_authorization_401_sem_log_e_sem_chamar_o_upstream(self) -> None:
        for header in (None, ""):
            self.build()
            with self.assertNoLogs("aurora", level="INFO"):
                error = await self.failure_of(header, COMMAND)
            self.assertEqual((error.status_code, error.message), (401, "token ausente"))
            self.assertEqual((self.metrics.payments, self.accounts.calls), (["failed"], []))

    async def test_authorization_e_checado_antes_do_payload(self) -> None:
        error = await self.failure_of(None, None)
        self.assertEqual(error.status_code, 401)

    async def test_payload_invalido_400_com_log_e_metrica(self) -> None:
        with self.assertLogs("aurora", level="INFO") as logs:
            error = await self.failure_of(AUTH, None)
        self.assertEqual((error.status_code, error.message),
                         (400, "billerName e amountCents (inteiro positivo, em centavos) sao obrigatorios"))
        self.assertEqual(logs.records[0].fields, {"result": "failed", "reason": "payload_invalido"})
        self.assertEqual((self.metrics.payments, self.accounts.calls), (["failed"], []))

    # ------------------------------------------------------------ erros do upstream
    async def test_status_e_mensagem_do_accounts_api_sao_repassados(self) -> None:
        cases = [
            (401, "token invalido ou expirado"), (404, "conta de origem ou destino nao encontrada"),
            (422, "saldo insuficiente"), (400, "conta de origem e destino nao podem ser iguais"), (500, "erro interno"),
        ]
        for status, message in cases:
            with self.subTest(status=status):
                self.build(FakeAccounts(UpstreamResponse(status, {"error": message})))
                with self.assertLogs("aurora", level="WARNING") as logs:
                    error = await self.failure_of(AUTH, COMMAND)
                self.assertEqual((error.status_code, error.message), (status, message))
                self.assertEqual(self.metrics.payments, ["failed"])
                self.assertEqual(logs.records[0].levelname, "WARNING")
                self.assertEqual(logs.records[0].fields["reason"], message)

    async def test_erro_sem_mensagem_usa_texto_padrao(self) -> None:
        for body in ({}, {"outra": "coisa"}, [], "texto", None):
            with self.subTest(body=body):
                self.build(FakeAccounts(UpstreamResponse(503, body)))
                with self.assertLogs("aurora", level="WARNING"):
                    error = await self.failure_of(AUTH, COMMAND)
                self.assertEqual((error.status_code, error.message), (503, "falha ao processar pagamento"))

    async def test_upstream_inacessivel_vira_502(self) -> None:
        errors = [ConnectionError("connection refused"), TimeoutError("timed out"), ValueError("corpo nao e JSON")]
        for error in errors:
            with self.subTest(error=type(error).__name__):
                self.build(FakeAccounts(error=error))
                with self.assertLogs("aurora", level="ERROR") as logs:
                    raised = await self.failure_of(AUTH, COMMAND)
                self.assertEqual((raised.status_code, raised.message), (502, "accounts-api indisponivel"))
                self.assertEqual(self.metrics.payments, ["failed"])
                self.assertEqual(logs.records[0].event, "payment_error")
                self.assertEqual(logs.records[0].fields,
                                 {"amountCents": 4500, "error": str(error)})
                self.assertNotIn(str(error), raised.message)

    async def test_qualquer_2xx_e_sucesso_e_corpo_nao_objeto_vira_so_billername(self) -> None:
        self.build(FakeAccounts(UpstreamResponse(200, ["inesperado"])))
        self.assertEqual(await self.service.create(AUTH, COMMAND), {"billerName": COMMAND.biller_name})
        self.assertEqual(self.metrics.payments, ["success"])


class UpstreamResponseTests(unittest.TestCase):
    def test_ok_cobre_apenas_2xx(self) -> None:
        for status, ok in ((199, False), (200, True), (201, True), (299, True), (300, False), (404, False), (500, False)):
            with self.subTest(status=status):
                self.assertIs(UpstreamResponse(status, {}).ok, ok)


class PayloadTests(unittest.TestCase):
    def test_validos(self) -> None:
        self.assertEqual(parse_payment_payload({"billerName": "Luz", "amountCents": 100}), PaymentCommand("Luz", 100))
        self.assertEqual(parse_payment_payload({"billerName": " Luz ", "amountCents": 100}), PaymentCommand("Luz", 100))
        self.assertEqual(parse_payment_payload({"billerName": "Luz", "amountCents": 100.0}), PaymentCommand("Luz", 100))
        self.assertEqual(parse_payment_payload({"billerName": "x" * 120, "amountCents": 1}).biller_name, "x" * 120)

    def test_invalidos(self) -> None:
        bad = [
            {}, {"billerName": "Luz"}, {"amountCents": 100},
            {"billerName": "", "amountCents": 100}, {"billerName": "   ", "amountCents": 100}, {"billerName": None, "amountCents": 100},
            {"billerName": 123, "amountCents": 100}, {"billerName": ["Luz"], "amountCents": 100},
            {"billerName": "x" * 121, "amountCents": 100},
            {"billerName": "Luz", "amountCents": 0}, {"billerName": "Luz", "amountCents": -5},
            {"billerName": "Luz", "amountCents": 1.5}, {"billerName": "Luz", "amountCents": "100"},
            {"billerName": "Luz", "amountCents": True}, {"billerName": "Luz", "amountCents": 2**63},
        ]
        for body in bad:
            with self.subTest(body=body):
                self.assertIsNone(parse_payment_payload(body))


if __name__ == "__main__":
    unittest.main()
