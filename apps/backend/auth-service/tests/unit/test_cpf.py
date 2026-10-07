"""Validação de CPF: equivalência com o `isValidCPF` original (vetores gerados pelo Node)."""

import json
import unittest
from pathlib import Path

from auth_service.domain import format_account_number, is_valid_cpf

GOLDEN = json.loads((Path(__file__).parent / "golden" / "auth_golden.json").read_text("utf-8"))["is_valid_cpf"]


class CpfGoldenTests(unittest.TestCase):
    def test_equivalente_ao_codigo_original_em_milhares_de_entradas(self) -> None:
        self.assertGreater(len(GOLDEN), 3000)
        self.assertGreater(sum(1 for _, expected in GOLDEN if expected), 300)  # há positivos suficientes
        mismatches = []
        for raw, expected in GOLDEN:
            value = None if raw == "__undefined__" else raw
            if is_valid_cpf(value) is not expected:
                mismatches.append((raw, expected))
        self.assertEqual(mismatches, [])


class CpfTests(unittest.TestCase):
    """Casos nomeados (os mesmos do teste unitário do Node)."""

    def test_aceita_cpf_valido_com_e_sem_mascara(self) -> None:
        self.assertTrue(is_valid_cpf("111.444.777-35"))
        self.assertTrue(is_valid_cpf("11144477735"))
        self.assertTrue(is_valid_cpf("529.982.247-25"))

    def test_rejeita_digito_verificador_errado(self) -> None:
        self.assertFalse(is_valid_cpf("111.444.777-36"))

    def test_rejeita_digitos_repetidos(self) -> None:
        self.assertFalse(is_valid_cpf("111.111.111-11"))
        self.assertFalse(is_valid_cpf("000.000.000-00"))

    def test_rejeita_tamanho_errado_e_vazio(self) -> None:
        for raw in ("1114447773", "111444777350", "", None, "abc", 0, False):
            with self.subTest(raw=raw):
                self.assertFalse(is_valid_cpf(raw))

    def test_digitos_de_outros_alfabetos_nao_contam(self) -> None:
        self.assertFalse(is_valid_cpf("١١١٤٤٤٧٧٧٣٥"))  # dígitos árabe-índicos


class AccountNumberTests(unittest.TestCase):
    def test_formato_sequencia_e_ultimo_digito(self) -> None:
        self.assertEqual(
            [format_account_number(n) for n in (6, 7, 10, 99999, 100000, 123456)],
            ["00006-6", "00007-7", "00010-0", "99999-9", "100000-0", "123456-6"],
        )


if __name__ == "__main__":
    unittest.main()
