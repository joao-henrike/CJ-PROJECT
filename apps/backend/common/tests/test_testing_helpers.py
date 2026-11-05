"""Os próprios helpers de teste precisam estar corretos (CPF gerado tem de ser válido)."""

import base64
import json
import unittest

import jwt

from aurora_testing import legacy_access_token, unique_cpf, unique_username


def _is_valid(cpf: str) -> bool:
    digits = [int(c) for c in cpf if c.isdigit()]
    if len(digits) != 11 or len(set(digits)) == 1:
        return False

    def dv(part: list[int]) -> int:
        remainder = sum(d * w for d, w in zip(part, range(len(part) + 1, 1, -1), strict=True)) % 11
        return 0 if remainder < 2 else 11 - remainder

    return dv(digits[:9]) == digits[9] and dv(digits[:10]) == digits[10]


class HelpersTests(unittest.TestCase):
    def test_cpf_gerado_e_valido_formatado_e_varia(self) -> None:
        generated = {unique_cpf() for _ in range(300)}
        self.assertGreater(len(generated), 250)
        for cpf in generated:
            self.assertRegex(cpf, r"^\d{3}\.\d{3}\.\d{3}-\d{2}$")
            self.assertTrue(_is_valid(cpf), cpf)

    def test_username_unico(self) -> None:
        self.assertEqual(len({unique_username() for _ in range(500)}), 500)

    def test_token_legado_decodifica_com_sub_numerico(self) -> None:
        token = legacy_access_token(3, "cliente3", "segredo-longo-o-bastante-para-hs256-1234")
        claims = jwt.decode(token, "segredo-longo-o-bastante-para-hs256-1234", algorithms=["HS256"],
                            options={"verify_sub": False})
        self.assertEqual((claims["sub"], claims["customerId"], claims["username"]), (3, 3, "cliente3"))
        self.assertEqual(claims["exp"] - claims["iat"], 3600)
        header = json.loads(base64.urlsafe_b64decode(token.split(".")[0] + "=="))
        self.assertEqual(header, {"alg": "HS256", "typ": "JWT"})


if __name__ == "__main__":
    unittest.main()


class MetricValueTests(unittest.TestCase):
    SAMPLE = (
        "# HELP bank_login_attempts_total x\n# TYPE bank_login_attempts_total counter\n"
        'bank_login_attempts_total{result="success"} 3.0\n'
        'bank_login_attempts_total{result="failure"} 5.0\n'
        'bank_http_requests_total{servico="auth-service",rota="/login",metodo="POST",status="200"} 7.0\n'
        'bank_http_requests_total_created{servico="x"} 99.0\n'
    )

    def test_le_series_por_labels(self) -> None:
        from aurora_testing import metric_value

        self.assertEqual(metric_value(self.SAMPLE, "bank_login_attempts_total", result="failure"), 5.0)
        self.assertEqual(metric_value(self.SAMPLE, "bank_http_requests_total", rota="/login", status="200"), 7.0)

    def test_serie_inexistente_vale_zero_e_nome_nao_casa_por_prefixo(self) -> None:
        from aurora_testing import metric_value

        self.assertEqual(metric_value(self.SAMPLE, "bank_login_attempts_total", result="outro"), 0.0)
        self.assertEqual(metric_value(self.SAMPLE, "bank_http_requests", rota="/login"), 0.0)
        self.assertEqual(metric_value("", "qualquer"), 0.0)
