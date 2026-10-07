"""load_settings: falha de configuração vira log `fatal` claro, sem vazar valores. Pulado sem pydantic-settings."""

import importlib.util
import unittest
from unittest import mock

HAS_PYDANTIC_SETTINGS = importlib.util.find_spec("pydantic_settings") is not None


@unittest.skipUnless(HAS_PYDANTIC_SETTINGS, "pacote pydantic-settings nao instalado")
class LoadSettingsTests(unittest.TestCase):
    def test_configuracao_invalida_encerra_com_log_fatal_sem_vazar_valores(self) -> None:
        from pydantic import SecretStr

        from aurora_common.settings import ServiceSettings, load_settings

        class Needs(ServiceSettings):
            jwt_secret: SecretStr
            db_name: str

        env = {"DB_NAME": "valor-sensivel-que-nao-pode-vazar", "PORT": "abc"}
        with mock.patch.dict("os.environ", env, clear=True), self.assertLogs("aurora", level="CRITICAL") as logs:
            with self.assertRaises(SystemExit) as ctx:
                load_settings(Needs)
        self.assertEqual(ctx.exception.code, 1)
        record = logs.records[0]
        self.assertEqual(record.event, "startup_error")
        problems = " ".join(record.fields["problems"])
        self.assertIn("JWT_SECRET", problems)  # nome da variável que falta
        self.assertIn("PORT", problems)  # e a que é inválida
        self.assertNotIn("valor-sensivel-que-nao-pode-vazar", str(record.fields))

    def test_log_level_e_normalizado_e_validado(self) -> None:
        from aurora_common.settings import ServiceSettings, load_settings

        with mock.patch.dict("os.environ", {"LOG_LEVEL": " debug "}, clear=True):
            self.assertEqual(load_settings(ServiceSettings).log_level, "DEBUG")
        with (
            mock.patch.dict("os.environ", {"LOG_LEVEL": "banana"}, clear=True),
            self.assertLogs("aurora", level="CRITICAL") as logs,
        ):
            with self.assertRaises(SystemExit):
                load_settings(ServiceSettings)
        self.assertIn("LOG_LEVEL", " ".join(logs.records[0].fields["problems"]))

    def test_configuracao_valida_e_devolvida(self) -> None:
        from aurora_common.settings import ServiceSettings, load_settings

        with mock.patch.dict("os.environ", {"PORT": "4001"}, clear=True):
            self.assertEqual(load_settings(ServiceSettings).port, 4001)


if __name__ == "__main__":
    unittest.main()
