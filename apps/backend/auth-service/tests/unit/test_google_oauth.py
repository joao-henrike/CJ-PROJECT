"""URL de autorização e verificação do ID token (com uma chave RSA gerada no teste)."""

import time
import unittest
from urllib.parse import parse_qs, urlparse

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from auth_service.google_oauth import GoogleIdTokenVerifier, build_authorization_url

CLIENT_ID = "123-abc.apps.googleusercontent.com"
CALLBACK = "http://localhost:8080/api/auth/google/callback"


def _keypair():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = private.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    return pem, private.public_key()


class AuthorizationUrlTests(unittest.TestCase):
    def test_parametros_do_fluxo_authorization_code(self) -> None:
        url = build_authorization_url(client_id=CLIENT_ID, redirect_uri=CALLBACK, state="estado.jwt.assinado")
        parsed = urlparse(url)
        self.assertEqual(
            f"{parsed.scheme}://{parsed.netloc}{parsed.path}", "https://accounts.google.com/o/oauth2/v2/auth"
        )
        query = parse_qs(parsed.query)
        self.assertEqual(query["client_id"], [CLIENT_ID])
        self.assertEqual(query["redirect_uri"], [CALLBACK])
        self.assertEqual(query["response_type"], ["code"])
        self.assertEqual(query["scope"], ["openid email profile"])
        self.assertEqual(query["prompt"], ["select_account"])
        self.assertEqual(query["state"], ["estado.jwt.assinado"])

    def test_espacos_do_scope_saem_como_percent20(self) -> None:
        url = build_authorization_url(client_id="c", redirect_uri="http://x/cb", state="s")
        self.assertIn("scope=openid%20email%20profile", url)
        self.assertIn("redirect_uri=http%3A%2F%2Fx%2Fcb", url)


class IdTokenVerifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self.private_pem, self.public_key = _keypair()
        self.verifier = GoogleIdTokenVerifier(CLIENT_ID, lambda _token: self.public_key)
        self.now = int(time.time())

    def token(self, **overrides) -> str:
        claims = {
            "iss": "https://accounts.google.com",
            "aud": CLIENT_ID,
            "sub": "1234567890",
            "email": "pessoa@gmail.com",
            "name": "Pessoa",
            "iat": self.now,
            "exp": self.now + 3600,
        }
        claims.update(overrides)
        return jwt.encode({k: v for k, v in claims.items() if v is not None}, self.private_pem, algorithm="RS256")

    def test_token_valido(self) -> None:
        claims = self.verifier.verify(self.token())
        self.assertEqual((claims["sub"], claims["email"], claims["name"]), ("1234567890", "pessoa@gmail.com", "Pessoa"))

    def test_emissor_sem_esquema_tambem_e_aceito(self) -> None:
        self.assertEqual(self.verifier.verify(self.token(iss="accounts.google.com"))["sub"], "1234567890")

    def test_rejeita_emissor_estranho(self) -> None:
        with self.assertRaises(jwt.InvalidIssuerError):
            self.verifier.verify(self.token(iss="https://evil.example.com"))

    def test_rejeita_audiencia_de_outro_cliente(self) -> None:
        with self.assertRaises(jwt.InvalidAudienceError):
            self.verifier.verify(self.token(aud="outro-client-id"))

    def test_rejeita_token_expirado_alem_da_tolerancia(self) -> None:
        with self.assertRaises(jwt.ExpiredSignatureError):
            self.verifier.verify(self.token(iat=self.now - 7200, exp=self.now - 3600))

    def test_tolera_pequeno_desvio_de_relogio(self) -> None:
        self.assertTrue(self.verifier.verify(self.token(iat=self.now - 3600, exp=self.now - 60)))  # expirou há 1 min

    def test_rejeita_assinatura_de_outra_chave(self) -> None:
        other_pem, _ = _keypair()
        forged = jwt.encode(
            {"iss": "https://accounts.google.com", "aud": CLIENT_ID, "sub": "1", "iat": self.now, "exp": self.now + 60},
            other_pem,
            algorithm="RS256",
        )
        with self.assertRaises(jwt.InvalidSignatureError):
            self.verifier.verify(forged)

    def test_rejeita_algoritmo_hmac_forjado_com_a_chave_publica(self) -> None:
        """Ataque clássico de confusão de algoritmo: HS256 assinado com o material da chave pública."""
        public_pem = self.public_key.public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        forged = jwt.encode(
            {"iss": "https://accounts.google.com", "aud": CLIENT_ID, "sub": "1", "iat": self.now, "exp": self.now + 60},
            "segredo-qualquer",
            algorithm="HS256",
        )
        with self.assertRaises(jwt.PyJWTError):
            self.verifier.verify(forged)
        self.assertTrue(public_pem)

    def test_rejeita_token_sem_claims_obrigatorias(self) -> None:
        for missing in ("sub", "exp", "iat", "aud", "iss"):
            with self.subTest(missing=missing), self.assertRaises(jwt.PyJWTError):
                self.verifier.verify(self.token(**{missing: None}))


if __name__ == "__main__":
    unittest.main()
