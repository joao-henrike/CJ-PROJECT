"""AuthSettings: variáveis de ambiente -> configuração tipada. Pulado sem pydantic-settings."""

import importlib.util
import unittest
from datetime import timedelta
from unittest import mock

HAS_PYDANTIC_SETTINGS = importlib.util.find_spec("pydantic_settings") is not None
BASE_ENV = {"DB_USER": "bank_admin", "DB_PASSWORD": "senha-do-banco", "DB_NAME": "banco_aurora", "JWT_SECRET": "s" * 40}
GOOGLE_ENV = {"GOOGLE_CLIENT_ID": "id", "GOOGLE_CLIENT_SECRET": "segredo", "GOOGLE_CALLBACK_URL": "http://x/cb"}


def load(env: dict[str, str]):
    from auth_service.settings import AuthSettings

    with mock.patch.dict("os.environ", env, clear=True):
        return AuthSettings()


@unittest.skipUnless(HAS_PYDANTIC_SETTINGS, "pacote pydantic-settings nao instalado")
class AuthSettingsTests(unittest.TestCase):
    def test_padroes(self) -> None:
        settings = load(BASE_ENV)
        self.assertEqual((settings.port, settings.db_host, settings.db_port), (3000, "localhost", 5432))
        self.assertEqual(settings.jwt_expires_in, timedelta(hours=1))
        self.assertEqual(settings.portal_base_url, "http://localhost:8080")
        self.assertFalse(settings.google_enabled)

    def test_jwt_expires_in_aceita_unidades_e_segundos(self) -> None:
        for raw, expected in (("30m", 1800), ("1h", 3600), ("7d", 604800), ("3600", 3600)):
            with self.subTest(raw=raw):
                self.assertEqual(load({**BASE_ENV, "JWT_EXPIRES_IN": raw}).jwt_expires_in.total_seconds(), expected)

    def test_jwt_expires_in_invalido_impede_a_subida(self) -> None:
        from pydantic import ValidationError

        for raw in ("abc", "0", "1x"):
            with self.subTest(raw=raw), self.assertRaises(ValidationError):
                load({**BASE_ENV, "JWT_EXPIRES_IN": raw})

    def test_google_so_habilita_com_as_tres_variaveis(self) -> None:
        self.assertTrue(load({**BASE_ENV, **GOOGLE_ENV}).google_enabled)
        for missing in GOOGLE_ENV:
            partial = {k: v for k, v in GOOGLE_ENV.items() if k != missing}
            with self.subTest(missing=missing):
                self.assertFalse(load({**BASE_ENV, **partial}).google_enabled)

    def test_variavel_vazia_equivale_a_nao_definida(self) -> None:
        """O docker-compose repassa `${GOOGLE_CLIENT_ID}` como "" quando o .env não define."""
        settings = load({**BASE_ENV, "GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": "", "GOOGLE_CALLBACK_URL": ""})
        self.assertFalse(settings.google_enabled)

    def test_variaveis_obrigatorias_ausentes_ou_vazias_falham(self) -> None:
        from pydantic import ValidationError

        for name in BASE_ENV:
            for broken in ({k: v for k, v in BASE_ENV.items() if k != name}, {**BASE_ENV, name: ""}):
                with self.subTest(name=name), self.assertRaises(ValidationError):
                    load(broken)

    def test_porta_invalida_e_variaveis_desconhecidas(self) -> None:
        from pydantic import ValidationError

        for port in ("abc", "0", "70000"):
            with self.subTest(port=port), self.assertRaises(ValidationError):
                load({**BASE_ENV, "PORT": port})
        self.assertEqual(load({**BASE_ENV, "BILLERS_ACCOUNT_NUMBER": "x", "PORT": "4001"}).port, 4001)

    def test_segredo_de_exemplo_e_rejeitado(self) -> None:
        from pydantic import ValidationError
        weak = {**BASE_ENV, "JWT_SECRET": "troque_este_segredo_por_uma_string_longa_e_aleatoria"}
        with self.assertRaises(ValidationError):
            load(weak)

    def test_segredo_nao_aparece_na_representacao_do_objeto(self) -> None:
        settings = load({**BASE_ENV, **GOOGLE_ENV})
        for secret in (BASE_ENV["JWT_SECRET"], BASE_ENV["DB_PASSWORD"], GOOGLE_ENV["GOOGLE_CLIENT_SECRET"]):
            self.assertNotIn(secret, repr(settings))
            self.assertNotIn(secret, str(settings))


if __name__ == "__main__":
    unittest.main()
