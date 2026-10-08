"""Testes das regras de Idempotency-Key e fingerprint."""

import unittest

from aurora_common.idempotency import (
    IDEMPOTENCY_KEY_MAX_LENGTH,
    context_digest,
    parse_idempotency_key,
    request_fingerprint,
)


class IdempotencyTests(unittest.TestCase):
    def test_aceita_uuid_e_forma_estruturada_entre_aspas(self) -> None:
        key = "8e03978e-40d5-43e8-bc93-6894a57f9324"
        self.assertEqual(parse_idempotency_key(key), key)
        self.assertEqual(parse_idempotency_key(f'"{key}"'), key)

    def test_rejeita_chave_vazia_invalida_ou_grande_demais(self) -> None:
        invalid = ("", " ", "a/b", "a b", "a" * (IDEMPOTENCY_KEY_MAX_LENGTH + 1))
        for key in invalid:
            with self.subTest(key=key):
                self.assertIsNone(parse_idempotency_key(key))

    def test_fingerprint_e_deterministico_e_muda_com_payload_ou_contexto(self) -> None:
        base = {"destIdentifier": "00002-2", "amountCents": 100}
        first = request_fingerprint(scope="transfer", payload=base)
        reordered = request_fingerprint(scope="transfer", payload={"amountCents": 100, "destIdentifier": "00002-2"})
        changed_amount = request_fingerprint(
            scope="transfer", payload={"destIdentifier": "00002-2", "amountCents": 101}
        )
        changed_context = request_fingerprint(scope="payment", payload=base, context="biller")
        self.assertEqual(first, reordered)
        self.assertNotEqual(first, changed_amount)
        self.assertNotEqual(first, changed_context)
        self.assertEqual(len(first), 64)

    def test_context_digest_nao_expoe_o_valor_original(self) -> None:
        digest = context_digest("Companhia de Agua")
        self.assertEqual(len(digest), 64)
        self.assertNotIn("Companhia", digest)


if __name__ == "__main__":
    unittest.main()
