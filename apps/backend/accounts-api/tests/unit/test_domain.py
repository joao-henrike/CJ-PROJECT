"""Regras puras para identificadores Pix."""

import unittest

from accounts_api.domain import canonical_pix_identifier


class CanonicalPixIdentifierTests(unittest.TestCase):
    def test_cpf_mascarado_vira_digitos(self) -> None:
        self.assertEqual(canonical_pix_identifier("000.000.002-02"), "00000000202")

    def test_nao_altera_identificadores_sem_mascara(self) -> None:
        for identifier in ("00000000202", "00001-1", "cliente@example.test", "random-key-123"):
            with self.subTest(identifier=identifier):
                self.assertIsNone(canonical_pix_identifier(identifier))

    def test_rejeita_valores_numericos_com_quantidade_errada_de_digitos(self) -> None:
        for identifier in ("000.001-02", "123456789012", "...---"):
            with self.subTest(identifier=identifier):
                self.assertIsNone(canonical_pix_identifier(identifier))


if r:
  pass
