"""PaymentsSettings: não precisa de banco nem de segredo de JWT. Pulado sem pydantic-settings."""

import importlib.util
import unittest
from unittest import mock

HAS_PYDANTIC_SETTINGS = importlib.util.find_spec("pydantic_settings") is not None


def load(env: dict[str, str]):
    from payments_service.settings import PaymentsSettings

    with mock.patch.dict("os.environ", env, clear=True):
        return PaymentsSettings()


@unittest.skipUnless(HAS_PYDANTIC_SETTINGS, "pacote pydantic-settings nao instalado")
class PaymentsSettingsTests(unittest.TestCase):
    def test_sobe_sem_nenhuma_variavel_e_nao_conhece_o_segredo_do_jwt(self) -> None:
        settings = load({})
        self.assertEqual(settings.accounts_api_url, "http://accounts-api:3000")
        self.assertEqual((settings.billers_account_number, settings.accounts_api_timeout_seconds), ("BILLERS-0", 10.0))
        self.assertFalse(hasattr(settings, "jwt_secret"))

    def test_variaveis(self) -> None:
        settings = load({"ACCOUNTS_API_URL": "http://x:1", "ACCOUNTS_API_TIMEOUT_SECONDS": "2.5", "PORT": "4003"})
        self.assertEqual((settings.accounts_api_url, settings.accounts_api_timeout_seconds, settings.port),
                         ("http://x:1", 2.5, 4003))

    def test_prazo_fora_dos_limites_e_rejeitado(self) -> None:
        from pydantic import ValidationError

        for raw in ("0", "-1", "61", "abc"):
            with self.subTest(raw=raw), self.assertRaises(ValidationError):
                load({"ACCOUNTS_API_TIMEOUT_SECONDS": raw})


if __name__ == "__main__":
    unittest.main()
