"""Formato do log JSON (contrato com Loki/Grafana e com a documentação)."""

import json
import logging
import re
import unittest

from aurora_common.jsonlog import LOGGER_NAME, JsonFormatter, log_event

ISO_MS_Z = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")


class _Collect(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []
        self.setFormatter(JsonFormatter("accounts-api"))

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(self.format(record))


class JsonLogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.handler = _Collect()
        self.logger = logging.getLogger(LOGGER_NAME)
        self.logger.addHandler(self.handler)
        self.logger.setLevel(logging.DEBUG)
        self.addCleanup(self.logger.removeHandler, self.handler)

    def emitted(self) -> dict:
        self.assertEqual(len(self.handler.lines), 1)
        return json.loads(self.handler.lines[0])

    def test_ordem_e_nomes_das_chaves(self) -> None:
        log_event("startup", port=3000)
        line = self.handler.lines[0]
        data = json.loads(line)
        self.assertEqual(list(data), ["level", "service", "event", "timestamp", "port"])
        self.assertEqual(data["level"], "info")
        self.assertEqual(data["service"], "accounts-api")
        self.assertEqual(data["event"], "startup")
        self.assertRegex(data["timestamp"], ISO_MS_Z)
        self.assertNotIn(" ", line.split('"timestamp"')[0])  # compacto, como JSON.stringify

    def test_niveis_usam_o_vocabulario_do_node(self) -> None:
        for level in ("debug", "info", "warn", "error", "fatal"):
            self.handler.lines.clear()
            log_event("x", level=level)
            self.assertEqual(self.emitted()["level"], level)

    def test_campos_de_negocio_preservam_ordem_e_tipos(self) -> None:
        log_event("login_attempt", level="warn", username=None, result="failure", ip="10.0.0.1")
        data = self.emitted()
        self.assertEqual(list(data)[4:], ["username", "result", "ip"])
        self.assertIsNone(data["username"])

    def test_nao_ascii_sai_como_utf8(self) -> None:
        log_event("x", reason="ação inválida")
        self.assertIn("ação inválida", self.handler.lines[0])

    def test_campos_sensiveis_sao_redigidos_ou_pseudonimizados(self) -> None:
        log_event(
            "transfer_attempt",
            username="cliente-secreto",
            email="pessoa@exemplo.com",
            ip="203.0.113.9",
            customerId=42,
            sourceAccountId=7,
            destAccountId=8,
            documentId="111.444.777-35",
            fullName="Pessoa Real",
            amountCents=12500,
            destIdentifier="pessoa@exemplo.com",
            token="jwt-secreto",
        )
        data = self.emitted()

        for field in (
            "documentId",
            "fullName",
            "amountCents",
            "destIdentifier",
            "token",
        ):
            self.assertEqual(data[field], "[REDACTED]")

        for field, raw in (
            ("username", "cliente-secreto"),
            ("email", "pessoa@exemplo.com"),
            ("ip", "203.0.113.9"),
            ("customerId", 42),
            ("sourceAccountId", 7),
            ("destAccountId", 8),
        ):
            self.assertTrue(data[field].startswith("sha256:"))
            self.assertNotIn(str(raw), data[field])


    def test_valor_gigante_e_truncado(self) -> None:
        log_event("x", username="a" * 100_000)
        value = self.emitted()["username"]
        self.assertLess(len(value), 600)
        self.assertTrue(value.endswith("…"))

    def test_campo_nao_sobrescreve_chave_reservada(self) -> None:
        log_event("real", **{"service": "forjado", "timestamp": "forjado"})
        data = self.emitted()
        self.assertEqual(data["service"], "accounts-api")
        self.assertEqual(data["field_service"], "forjado")

    def test_valores_nao_serializaveis_nao_quebram_o_log(self) -> None:
        log_event("x", obj=object())
        self.assertIn("obj", self.emitted())

    def test_registro_de_biblioteca_vira_evento_json(self) -> None:
        record = logging.LogRecord("uvicorn.error", logging.WARNING, __file__, 1, "aviso %s", ("x",), None)
        data = json.loads(self.handler.format(record))
        self.assertEqual(data["level"], "warn")
        self.assertEqual(data["event"], "uvicorn.error")
        self.assertEqual(data["message"], "aviso x")


if __name__ == "__main__":
    unittest.main()
