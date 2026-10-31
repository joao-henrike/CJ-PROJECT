"""TokenService: compatibilidade com tokens legados do Node e endurecimentos."""

import time
import unittest
from datetime import timedelta

import jwt

from aurora_testing import node_style_token
from aurora_common.security import (
    AuthenticatedUser,
    InvalidTokenError,
    TokenService,
    parse_bearer_token,
)

SECRET = "segredo-de-teste-com-mais-de-trinta-e-dois-caracteres"


def node_token(payload: dict, alg: str = "HS256") -> str:
    return node_style_token(payload, SECRET, alg)


class AccessTokenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tokens = TokenService(SECRET)

    def test_ida_e_volta(self) -> None:
        token = self.tokens.issue_access_token(user_id=7, customer_id=42, username="cliente1")
        self.assertEqual(
            self.tokens.verify_access_token(token),
            AuthenticatedUser(customer_id=42, username="cliente1"),
        )

    def test_formato_das_claims(self) -> None:
        token = self.tokens.issue_access_token(user_id=7, customer_id=42, username="cliente1")
        claims = jwt.decode(token, SECRET, algorithms=["HS256"])
        self.assertEqual(claims["sub"], "7")  # string, conforme RFC 7519
        self.assertEqual(claims["customerId"], 42)  # inteiro, como no Node
        self.assertEqual(claims["username"], "cliente1")
        self.assertEqual(claims["exp"] - claims["iat"], 3600)

    def test_ttl_configuravel(self) -> None:
        service = TokenService(SECRET, access_ttl=timedelta(minutes=5))
        claims = jwt.decode(
            service.issue_access_token(user_id=1, customer_id=1, username=None),
            SECRET,
            algorithms=["HS256"],
        )
        self.assertEqual(claims["exp"] - claims["iat"], 300)
        self.assertNotIn("username", claims)

    def test_aceita_token_legado_do_node(self) -> None:
        """Token de 1h emitido pelo Node antes da virada: sub numérico e iat presente."""
        now = int(time.time())
        legacy = node_token(
            {"sub": 3, "customerId": 3, "username": "cliente3", "iat": now, "exp": now + 3600}
        )
        self.assertEqual(self.tokens.verify_access_token(legacy).customer_id, 3)

    def test_tolera_iat_no_futuro_por_desvio_de_relogio(self) -> None:
        """O jsonwebtoken não valida `iat`; o PyJWT valida por padrão e quebraria nós com relógio adiantado."""
        now = int(time.time())
        token = node_token({"customerId": 1, "iat": now + 120, "exp": now + 3600})
        self.assertEqual(self.tokens.verify_access_token(token).customer_id, 1)

    def test_rejeita_token_expirado(self) -> None:
        past = TokenService(SECRET, now=lambda: time.time() - 7200)
        token = past.issue_access_token(user_id=1, customer_id=1, username="x")
        with self.assertRaises(InvalidTokenError):
            self.tokens.verify_access_token(token)

    def test_rejeita_segredo_errado(self) -> None:
        token = TokenService("outro-segredo").issue_access_token(user_id=1, customer_id=1, username="x")
        with self.assertRaises(InvalidTokenError):
            self.tokens.verify_access_token(token)

    def test_rejeita_lixo(self) -> None:
        for garbage in ("", "abc", "a.b.c", "Bearer x"):
            with self.subTest(garbage=garbage), self.assertRaises(InvalidTokenError):
                self.tokens.verify_access_token(garbage)

    def test_rejeita_alg_none(self) -> None:
        unsigned = jwt.encode({"customerId": 1, "exp": int(time.time()) + 60}, "", algorithm="none")
        with self.assertRaises(InvalidTokenError):
            self.tokens.verify_access_token(unsigned)

    def test_rejeita_outros_algoritmos_hmac(self) -> None:
        """Só HS256 é emitido; aceitar HS512 seria superfície desnecessária."""
        now = int(time.time())
        token = node_token({"customerId": 1, "exp": now + 60}, alg="HS512")
        with self.assertRaises(InvalidTokenError):
            self.tokens.verify_access_token(token)

    def test_exige_exp(self) -> None:
        token = node_token({"customerId": 1})
        with self.assertRaises(InvalidTokenError):
            self.tokens.verify_access_token(token)

    def test_exige_customer_id_inteiro(self) -> None:
        now = int(time.time())
        for claim in (None, "1", True, 1.5, [1]):
            payload = {"exp": now + 60}
            if claim is not None:
                payload["customerId"] = claim
            with self.subTest(customerId=claim), self.assertRaises(InvalidTokenError):
                self.tokens.verify_access_token(node_token(payload))


class StateTokenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tokens = TokenService(SECRET)

    def test_state_valido(self) -> None:
        self.tokens.verify_state_token(self.tokens.issue_state_token())

    def test_state_e_unico_a_cada_chamada(self) -> None:
        self.assertNotEqual(self.tokens.issue_state_token(), self.tokens.issue_state_token())

    def test_state_expira_em_5_minutos(self) -> None:
        claims = jwt.decode(self.tokens.issue_state_token(), SECRET, algorithms=["HS256"])
        self.assertEqual(claims["exp"] - claims["iat"], 300)
        self.assertEqual(claims["purpose"], "oauth_state")
        self.assertEqual(len(claims["nonce"]), 16)

    def test_state_expirado_ou_ausente(self) -> None:
        past = TokenService(SECRET, now=lambda: time.time() - 3600)
        for bad in (past.issue_state_token(), "", None, "nao-e-jwt"):
            with self.subTest(state=bad), self.assertRaises(InvalidTokenError):
                self.tokens.verify_state_token(bad)

    def test_access_token_nao_serve_como_state(self) -> None:
        access = self.tokens.issue_access_token(user_id=1, customer_id=1, username="x")
        with self.assertRaises(InvalidTokenError):
            self.tokens.verify_state_token(access)

    def test_state_nao_serve_como_access_token(self) -> None:
        with self.assertRaises(InvalidTokenError):
            self.tokens.verify_access_token(self.tokens.issue_state_token())


class ParseBearerTests(unittest.TestCase):
    def test_casos(self) -> None:
        cases = {
            "Bearer abc": "abc",
            "bearer abc": "abc",
            "BEARER abc": "abc",
            "  Bearer   abc  ": "abc",
            "Bearer\tabc": "abc",
            "Foo abc": "",
            "Basic abc": "",
            "Bearer": "",
            "Bearer abc extra": "",
            "abc": "",
            "": "",
            None: "",
        }
        for header, expected in cases.items():
            with self.subTest(header=header):
                self.assertEqual(parse_bearer_token(header), expected)


if __name__ == "__main__":
    unittest.main()
