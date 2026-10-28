"""Validação do POST /transfers e formato exato do JSON devolvido."""

import unittest
from datetime import datetime, timezone

from accounts_api.models import (
    AccountSummary, LookupView, Party, PixKey, Profile, ProfileView, ReceiptView,
    Statement, StatementItem, TransferReceipt,
)
from accounts_api.payloads import TransferCommand, parse_transfer_payload
from accounts_api.presenters import (
    balance_json, lookup_json, profile_json, receipt_json, statement_json, transfer_json,
)

WHEN = datetime(2026, 9, 15, 3, 29, 0, 123456, tzinfo=timezone.utc)
WHEN_JSON = "2026-09-15T03:29:00.123Z"


class TransferPayloadTests(unittest.TestCase):
    def test_validos(self) -> None:
        cases = [
            ({"destIdentifier": "00002-2", "amountCents": 100}, TransferCommand("00002-2", 100)),
            ({"destIdentifier": "a@b.c", "amountCents": 100.0}, TransferCommand("a@b.c", 100)),  # JSON "100.0"
            ({"destIdentifier": "x", "amountCents": 1e2}, TransferCommand("x", 100)),             # JSON "1e2"
            ({"destIdentifier": " ", "amountCents": 1}, TransferCommand(" ", 1)),                  # só espaço é truthy no JS
            ({"destIdentifier": "x", "amountCents": 2**63 - 1, "extra": "ignorado"}, TransferCommand("x", 2**63 - 1)),
        ]
        for body, expected in cases:
            with self.subTest(body=body):
                self.assertEqual(parse_transfer_payload(body), expected)

    def test_invalidos(self) -> None:
        bad_amounts = [0, -1, 1.5, "100", None, True, False, [], {}, float("nan"), float("inf"), 2**63]
        for amount in bad_amounts:
            with self.subTest(amountCents=amount):
                self.assertIsNone(parse_transfer_payload({"destIdentifier": "00002-2", "amountCents": amount}))
        for dest in ("", None, 123, 0, ["00002-2"], {"a": 1}, True):
            with self.subTest(destIdentifier=dest):
                self.assertIsNone(parse_transfer_payload({"destIdentifier": dest, "amountCents": 100}))
        self.assertIsNone(parse_transfer_payload({}))
        self.assertIsNone(parse_transfer_payload({"destIdentifier": "x"}))
        self.assertIsNone(parse_transfer_payload({"amountCents": 100}))

    def test_idempotency_key_validation(self) -> None:
        body = {"destIdentifier": "00002-2", "amountCents": 100}
        self.assertEqual(parse_transfer_payload(body, idempotency_key="transfer-1").idempotency_key, "transfer-1")
        for key in ("x" * 129, "bad key", "ümlaut"):
            with self.subTest(key=key):
                self.assertIsNone(parse_transfer_payload(body, idempotency_key=key))


class PresenterTests(unittest.TestCase):
    account = AccountSummary(7, "00007-7", 12345, "active")

    def test_saldo(self) -> None:
        self.assertEqual(list(balance_json(self.account).items()),
                         [("id", 7), ("accountNumber", "00007-7"), ("balanceCents", 12345),
                          ("blockedBalanceCents", 0), ("availableBalanceCents", 12345), ("status", "active")])

    def test_perfil(self) -> None:
        view = ProfileView(Profile(3, "Fulana de Tal", None, WHEN, self.account), [PixKey("email", "f@t.com")])
        data = profile_json(view)
        self.assertEqual(list(data), ["customerId", "fullName", "documentId", "customerSince", "account", "pixKeys"])
        self.assertIsNone(data["documentId"])                        # null é preservado, não omitido
        self.assertEqual(data["customerSince"], WHEN_JSON)
        self.assertEqual(data["pixKeys"], [{"type": "email", "value": "f@t.com"}])

    def test_extrato(self) -> None:
        item = StatementItem(5, "out", "payment", "failed", "saldo_insuficiente", 900, "BILLERS-0", WHEN)
        data = statement_json(Statement(total=11, limit=10, offset=10, items=[item]))
        self.assertEqual(list(data), ["total", "limit", "offset", "items"])
        self.assertEqual(list(data["items"][0]),
                         ["id", "direction", "kind", "status", "failureReason", "amountCents", "counterparty", "createdAt"])
        self.assertEqual(data["items"][0]["createdAt"], WHEN_JSON)

    def test_extrato_com_falha_nula_continua_com_a_chave(self) -> None:
        item = StatementItem(1, "in", "transfer", "success", None, 1, "00001-1", WHEN)
        self.assertIsNone(statement_json(Statement(1, 25, 0, [item]))["items"][0]["failureReason"])

    def test_lookup(self) -> None:
        self.assertEqual(lookup_json(LookupView("00002-2", "Cliente T**** D***", "active")),
                         {"accountNumber": "00002-2", "holderName": "Cliente T**** D***", "status": "active"})

    def test_comprovante_usa_from_e_to(self) -> None:
        view = ReceiptView(9, "out", "payment", "success", None, 500, WHEN,
                           Party("BILLERS-0", "Pagamento de contas"),
                           Party("BILLERS-0", "Pagamento de contas"), biller_name="Companhia de Água")
        data = receipt_json(view)
        self.assertEqual(list(data), ["id", "direction", "kind", "status", "failureReason", "amountCents",
                                      "createdAt", "billerName", "from", "to"])
        self.assertEqual(data["billerName"], "Companhia de Água")
        self.assertEqual(data["from"], {"accountNumber": "BILLERS-0", "holderName": "Pagamento de contas"})

    def test_transferencia(self) -> None:
        data = transfer_json(TransferReceipt(42, 7000, WHEN))
        self.assertEqual(list(data.items()),
                         [("transactionId", 42), ("status", "success"), ("amountCents", 7000), ("createdAt", WHEN_JSON)])


if __name__ == "__main__":
    unittest.main()
