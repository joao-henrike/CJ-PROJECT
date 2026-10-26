"""AccountsSettings: variáveis de ambiente -> configuração tipada. Pulado sem pydantic-settings."""

import importlib.util
import unittest
from unittest import mock

HAS_PYDANTIC_SETTINGS = importlib.util.find_spec("pydantic_settings") is not None
BASE_ENV = {"DB_USER": "bank_admin", "DB_PASSWORD": "senha-do-banco", "DB_NAME": "banco_aurora", "JWT_SECRET": "s" * 40}


def load(env: dict[str, str]):
    from accounts_api.settings import AccountsSettings

    with mock.patch.dict("os.environ", env, clear=True):
        return AccountsSettings()


@unittest.skipUnless(HAS_PYDANTIC_SETTINGS, "pacote pydantic-settings nao instalado")
class AccountsSettingsTests(unittest.TestCase):
    def test_padroes(self) -> None:
        settings = load(BASE_ENV)
        self.assertEqual((settings.port, settings.billers_account_number), (3000, "BILLERS-0"))

    def test_conta_de_billers_configuravel_e_vazio_vale_o_padrao(self) -> None:
        self.assertEqual(load({**BASE_ENV, "BILLERS_ACCOUNT_NUMBER": "BILLERS-9"}).billers_account_number, "BILLERS-9")
        self.assertEqual(load({**BASE_ENV, "BILLERS_ACCOUNT_NUMBER": ""}).billers_account_number, "BILLERS-0")

    def test_segredo_de_exemplo_e_rejeitado(self) -> None:
        from pydantic import ValidationError
        weak = {**BASE_ENV, "JWT_SECRET": "troque_este_segredo_por_uma_string_longa_e_aleatoria"}
        with self.assertRaises(ValidationError):
            load(weak)

    def test_obrigatorias(self) -> None:
        from pydantic import ValidationError

        for name in BASE_ENV:
            with self.subTest(name=name), self.assertRaises(ValidationError):
                load({k: v for k, v in BASE_ENV.items() if k != name})


if __name__ == "__main__":
    unittest.main()
