"""Durações, datas no formato do JS, utilitários de rede e erros."""

import unittest
from datetime import datetime, timedelta, timezone

from aurora_common.durations import parse_duration
from aurora_common.errors import AppError, internal_errors
from aurora_common.netutil import choose_client_ip, encode_uri_component, json_object_from_body
from aurora_common.timefmt import to_js_iso


class DurationTests(unittest.TestCase):
    def test_validas(self) -> None:
        cases = {
            "1h": 3600,
            "30m": 1800,
            "7d": 604800,
            "90s": 90,
            "2 days": 172800,
            "1.5h": 5400,
            "15 minutes": 900,
            "1w": 604800,
            "3600": 3600,
            " 1H ": 3600,
            3600: 3600,
            90.0: 90,
        }
        for raw, seconds in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(parse_duration(raw), timedelta(seconds=seconds))

    def test_timedelta_passa_direto(self) -> None:
        self.assertEqual(parse_duration(timedelta(hours=2)), timedelta(hours=2))

    def test_invalidas(self) -> None:
        for raw in ("", "abc", "1x", "0", "0h", "-1h", "h", "1 h m", True, timedelta(0), 0):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_duration(raw)


class JsIsoTests(unittest.TestCase):
    def test_formato_do_date_toisostring(self) -> None:
        moment = datetime(2026, 9, 15, 3, 29, 0, 123456, tzinfo=timezone.utc)
        self.assertEqual(to_js_iso(moment), "2026-09-15T03:29:00.123Z")  # trunca, não arredonda

    def test_converte_para_utc(self) -> None:
        moment = datetime(2026, 9, 15, 0, 29, 0, 999999, tzinfo=timezone(timedelta(hours=-3)))
        self.assertEqual(to_js_iso(moment), "2026-09-15T03:29:00.999Z")

    def test_naive_e_tratado_como_utc(self) -> None:
        self.assertEqual(to_js_iso(datetime(2026, 1, 2, 3, 4, 5)), "2026-01-02T03:04:05.000Z")


class NetUtilTests(unittest.TestCase):
    def test_ip_do_cabecalho_valido_tem_prioridade(self) -> None:
        self.assertEqual(choose_client_ip("203.0.113.9", "172.18.0.5"), "203.0.113.9")
        self.assertEqual(choose_client_ip(" 2001:db8::1 ", "172.18.0.5"), "2001:db8::1")

    def test_cabecalho_invalido_ou_ausente_cai_no_par_tcp(self) -> None:
        for header in (None, "", "lixo", "1.2.3.4, 5.6.7.8", "x" * 5000):
            with self.subTest(header=header):
                self.assertEqual(choose_client_ip(header, "172.18.0.5"), "172.18.0.5")
        self.assertIsNone(choose_client_ip(None, None))

    def test_encode_uri_component_igual_ao_javascript(self) -> None:
        # Valores gerados por encodeURIComponent no Node.
        self.assertEqual(encode_uri_component("a b&c=d/é!*'()~"), "a%20b%26c%3Dd%2F%C3%A9!*'()~")
        self.assertEqual(encode_uri_component("access_denied"), "access_denied")
        self.assertEqual(encode_uri_component("cliente@aurora.test"), "cliente%40aurora.test")

    def test_corpo_json(self) -> None:
        ok = json_object_from_body("application/json; charset=utf-8", b'{"a": 1}')
        self.assertEqual(ok, {"a": 1})

    def test_corpo_leniente_como_express(self) -> None:
        for content_type, raw in (
            ("text/plain", b'{"a":1}'),
            (None, b'{"a":1}'),
            ("application/json", b""),
            ("application/json", b"  "),
            ("application/json", b"[1,2]"),
            ("application/json", b"5"),
        ):
            with self.subTest(content_type=content_type, raw=raw):
                self.assertEqual(json_object_from_body(content_type, raw), {})

    def test_json_malformado_e_400(self) -> None:
        for raw in (b"{", b'{"a":', b"\xff\xfe\x00", b"[" * 200_000):
            with self.subTest(raw=raw[:10]), self.assertRaises(AppError) as ctx:
                json_object_from_body("application/json", raw)
            self.assertEqual(ctx.exception.status_code, 400)


class InternalErrorsTests(unittest.TestCase):
    def test_erro_inesperado_vira_500_e_loga_sem_vazar_detalhe(self) -> None:
        with self.assertLogs("aurora", level="ERROR") as logs:
            with self.assertRaises(AppError) as ctx:
                with internal_errors("balance_query_error", customerId=3):
                    raise RuntimeError("senha do banco: " + "x" * 7)
        self.assertEqual((ctx.exception.status_code, ctx.exception.message), (500, "erro interno"))
        self.assertEqual(logs.records[0].event, "balance_query_error")
        self.assertEqual(logs.records[0].fields, {"customerId": 3, "error": "senha do banco: " + "x" * 7})

    def test_erro_esperado_passa_intacto(self) -> None:
        with self.assertRaises(AppError) as ctx:
            with internal_errors("x"):
                raise AppError(404, "conta nao encontrada")
        self.assertEqual(ctx.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()


class ErrorMessageTests(unittest.TestCase):
    """Logs de erro não podem vazar dados do usuário presentes no texto completo do psycopg."""

    class FakePgError(Exception):
        """Imita o psycopg.errors.*: str() traz o DETAIL com o valor; diag.message_primary não."""

        def __init__(self) -> None:
            super().__init__(
                'duplicate key value violates unique constraint "customers_document_id_key"\n'
                "DETAIL:  Key (document_id)=(111.444.777-35) already exists."
            )
            self.diag = type(
                "Diag",
                (),
                {"message_primary": 'duplicate key value violates unique constraint "customers_document_id_key"'},
            )()

    def test_erro_do_postgres_usa_so_a_mensagem_principal(self) -> None:
        from aurora_common.errors import error_message

        message = error_message(self.FakePgError())
        self.assertIn("duplicate key value", message)
        self.assertNotIn("111.444.777-35", message)

    def test_erro_comum_usa_str(self) -> None:
        from aurora_common.errors import error_message

        self.assertEqual(error_message(RuntimeError("falha x")), "falha x")
        self.assertEqual(error_message(ValueError()), "")

    def test_diag_sem_mensagem_principal_cai_no_str(self) -> None:
        from aurora_common.errors import error_message

        weird = RuntimeError("texto")
        weird.diag = type("Diag", (), {"message_primary": None})()
        self.assertEqual(error_message(weird), "texto")

    def test_internal_errors_nao_vaza_o_detail_no_log(self) -> None:
        with self.assertLogs("aurora", level="ERROR") as logs:
            with self.assertRaises(AppError):
                with internal_errors("lookup_error"):
                    raise self.FakePgError()
        self.assertNotIn("111.444.777-35", str(logs.records[0].fields))
