"""Regras do auth-service: login, cadastro e login com Google (sem I/O real)."""

import time
import unittest
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import jwt

from aurora_common.errors import AppError
from aurora_common.security import TokenService
from auth_service.models import GoogleProfile
from auth_service.payloads import LoginData, SignupData, parse_login_payload, parse_signup_payload
from auth_service.services import AuthService
from tests.unit.fakes import FakeDatabase, FakeGoogle, FakeHasher, RecordingMetrics, Store

SECRET = "segredo-de-teste-com-mais-de-trinta-e-dois-caracteres"
PORTAL = "http://localhost:8080"
VALID_CPF = "111.444.777-35"


def signup_data(**overrides) -> SignupData:
    base = {"full_name": "Fulana de Tal", "username": "fulana", "password": "senha-forte-123",
            "document_id": None, "document_malformed": False}
    return SignupData(**{**base, **overrides})


class AuthTestCase(unittest.IsolatedAsyncioTestCase):
    google_enabled = True

    def setUp(self) -> None:
        self.store, self.hasher, self.metrics = Store(), FakeHasher(), RecordingMetrics()
        self.tokens = TokenService(SECRET, timedelta(hours=1))
        self.google = FakeGoogle() if self.google_enabled else None
        self.service = AuthService(db=FakeDatabase(self.store), hasher=self.hasher, tokens=self.tokens,
                                   metrics=self.metrics, google=self.google, portal_base_url=PORTAL)

    async def failure_of(self, awaitable) -> AppError:
        with self.assertRaises(AppError) as ctx:
            await awaitable
        return ctx.exception

    async def register(self, **overrides):
        return await self.service.signup(signup_data(**overrides))


class PayloadParsingTests(unittest.TestCase):
    def test_login_leniente(self) -> None:
        self.assertEqual(parse_login_payload({"username": "a", "password": "b"}), LoginData("a", "b"))
        for body in ({}, {"username": 1, "password": ["x"]}, {"username": "", "password": None}):
            with self.subTest(body=body):
                self.assertEqual(parse_login_payload(body), LoginData(None, None))

    def test_signup_documento(self) -> None:
        full = {"fullName": "A", "username": "u", "password": "p"}
        self.assertEqual(parse_signup_payload({**full, "documentId": VALID_CPF}).document_id, VALID_CPF)
        for absent in ("", None, 0, False):
            data = parse_signup_payload({**full, "documentId": absent})
            self.assertEqual((data.document_id, data.document_malformed), (None, False))
        for malformed in (123, ["1"], {"a": 1}, True):
            data = parse_signup_payload({**full, "documentId": malformed})
            self.assertEqual((data.document_id, data.document_malformed), (None, True))


class LoginTests(AuthTestCase):
    async def asyncSetUp(self) -> None:
        await self.register()
        self.metrics.signups.clear()

    async def test_sucesso_devolve_token_com_as_claims_esperadas(self) -> None:
        with self.assertLogs("aurora", level="INFO") as logs:
            result = await self.service.login(LoginData("fulana", "senha-forte-123"), "203.0.113.9")
        claims = jwt.decode(result.token, SECRET, algorithms=["HS256"])
        self.assertEqual((claims["customerId"], claims["username"]), (result.customer_id, "fulana"))
        self.assertEqual(result.full_name, "Fulana de Tal")
        self.assertEqual(self.metrics.logins, ["success"])
        self.assertEqual((logs.records[0].event, logs.records[0].fields),
                         ("login_attempt", {"result": "success"}))

    async def test_campos_ausentes(self) -> None:
        with self.assertLogs("aurora", level="INFO") as logs:
            error = await self.failure_of(self.service.login(LoginData(None, None), "10.0.0.1"))
        self.assertEqual((error.status_code, error.message), (400, "username e password sao obrigatorios"))
        self.assertEqual(logs.records[0].fields,
                         {"result": "failure", "reason": "campos_ausentes"})
        self.assertEqual(self.metrics.logins, ["failure"])
        self.assertEqual(self.hasher.verify_calls, [])

    async def test_usuario_inexistente_tambem_paga_o_custo_do_bcrypt(self) -> None:
        """Sem isso, o tempo de resposta revelaria quais usernames existem."""
        with self.assertLogs("aurora", level="WARNING") as logs:
            error = await self.failure_of(self.service.login(LoginData("fantasma", "qualquer"), "10.0.0.1"))
        self.assertEqual((error.status_code, error.message), (401, "credenciais invalidas"))
        self.assertEqual(self.hasher.verify_calls, [("qualquer", None)])
        self.assertEqual(logs.records[0].levelname, "WARNING")
        self.assertEqual(logs.records[0].fields["reason"], "credenciais_invalidas")
        self.assertEqual(self.metrics.logins, ["failure"])

    async def test_senha_errada_tem_a_mesma_resposta_que_usuario_inexistente(self) -> None:
        wrong = await self.failure_of(self.service.login(LoginData("fulana", "errada"), None))
        ghost = await self.failure_of(self.service.login(LoginData("fantasma", "errada"), None))
        self.assertEqual((wrong.status_code, wrong.message), (ghost.status_code, ghost.message))

    async def test_conta_google_nao_loga_por_senha(self) -> None:
        await self.service.google_callback(code="c", state=self.tokens.issue_state_token(), error=None)
        email_as_username = await self.failure_of(self.service.login(LoginData("pessoa@gmail.com", "x"), None))
        self.assertEqual(email_as_username.status_code, 401)

    async def test_falha_de_banco_vira_500_sem_vazar_detalhe(self) -> None:
        self.store.fail_on = "find_local_user"
        with self.assertLogs("aurora", level="ERROR") as logs:
            error = await self.failure_of(self.service.login(LoginData("fulana", "x"), None))
        self.assertEqual((error.status_code, error.message), (500, "erro interno"))
        self.assertEqual(logs.records[0].event, "login_error")
        self.assertNotIn("username", logs.records[0].fields)


class PasswordChangeTests(AuthTestCase):
    async def asyncSetUp(self) -> None:
        await self.register()
        self.metrics.signups.clear()

    async def test_altera_senha_apenas_com_senha_atual_correta(self) -> None:
        await self.service.change_password(
            username="fulana",
            current_password="senha-forte-123",
            new_password="nova-senha-456",
        )
        result = await self.service.login(LoginData("fulana", "nova-senha-456"), None)
        self.assertEqual(result.full_name, "Fulana de Tal")
        async with self.service._db.repository() as repo:
            user = await repo.find_local_user("fulana")
        self.assertFalse(await self.hasher.verify("senha-forte-123", user.password_hash))

    async def test_rejeita_senha_atual_incorreta(self) -> None:
        error = await self.failure_of(self.service.change_password(
            username="fulana", current_password="senha-errada", new_password="nova-senha-456"
        ))
        self.assertEqual((error.status_code, error.message), (400, "senha atual invalida"))

    async def test_rejeita_nova_senha_curta(self) -> None:
        error = await self.failure_of(self.service.change_password(
            username="fulana", current_password="senha-forte-123", new_password="curta"
        ))
        self.assertEqual((error.status_code, error.message), (400, "a senha deve ter no minimo 8 caracteres"))

    async def test_rejeita_troca_para_mesma_senha(self) -> None:
        error = await self.failure_of(self.service.change_password(
            username="fulana", current_password="senha-forte-123", new_password="senha-forte-123"
        ))
        self.assertEqual((error.status_code, error.message), (400, "a nova senha deve ser diferente da atual"))


class SignupTests(AuthTestCase):
    async def test_sucesso(self) -> None:
        with self.assertLogs("aurora", level="INFO") as logs:
            result = await self.register(document_id=VALID_CPF)
        self.assertEqual(result.account_number, "00006-6")      # nextval inicial do schema
        self.assertEqual(result.full_name, "Fulana de Tal")
        (customer,) = self.store.customers.values()
        self.assertEqual(customer["document_id"], "11144477735")  # CPF canonico
        self.assertEqual(self.store.pix_keys, [{"account_id": 1, "key_type": "cpf", "key_value": "11144477735"}])
        (user,) = self.store.users.values()
        self.assertEqual((user["auth_provider"], user["password_hash"]), ("local", "hashed:senha-forte-123"))
        self.assertEqual(self.store.accounts[0]["balance"], 0)  # saldo zero
        self.assertEqual(self.metrics.signups, [("local", "success")])
        self.assertEqual(logs.records[0].fields, {"customerId": result.customer_id, "provider": "local", "result": "success"})
        claims = jwt.decode(result.token, SECRET, algorithms=["HS256"])
        self.assertEqual((claims["customerId"], claims["username"]), (result.customer_id, "fulana"))

    async def test_numeros_de_conta_sao_sequenciais(self) -> None:
        first = await self.register(username="a1")
        second = await self.register(username="a2")
        self.assertEqual((first.account_number, second.account_number), ("00006-6", "00007-7"))

    async def test_cpf_e_opcional_e_nulo_nao_conflita(self) -> None:
        await self.register(username="a1")
        await self.register(username="a2")
        self.assertEqual(len(self.store.customers), 2)

    async def test_campos_obrigatorios_nao_contam_metrica(self) -> None:
        for field in ("full_name", "username", "password"):
            with self.subTest(field=field):
                error = await self.failure_of(self.register(**{field: None}))
                self.assertEqual((error.status_code, error.message),
                                 (400, "fullName, username e password sao obrigatorios"))
        self.assertEqual(self.metrics.signups, [])

    async def test_validacoes_contam_falha(self) -> None:
        cases = [
            ({"password": "1234567"}, "a senha deve ter no minimo 8 caracteres"),
            ({"document_id": "123.456.789-10"}, "CPF invalido"),
            ({"document_id": "111.111.111-11"}, "CPF invalido"),
            ({"document_malformed": True}, "CPF invalido"),
            ({"document_id": VALID_CPF + " " * 10}, "CPF invalido"),   # > 20 caracteres
            ({"full_name": "x" * 121}, "fullName deve ter no maximo 120 caracteres"),
            ({"username": "u" * 61}, "username deve ter no maximo 60 caracteres"),
        ]
        for overrides, message in cases:
            with self.subTest(overrides=overrides):
                self.metrics.signups.clear()
                error = await self.failure_of(self.register(**overrides))
                self.assertEqual((error.status_code, error.message), (400, message))
                self.assertEqual(self.metrics.signups, [("local", "failure")])
        self.assertEqual(self.store.users, {})

    async def test_senha_de_8_caracteres_e_aceita(self) -> None:
        await self.register(password="12345678")

    async def test_cpf_com_ou_sem_mascara_e_valido(self) -> None:
        await self.register(username="a1", document_id=VALID_CPF)
        await self.register(username="a2", document_id="52998224725")

    async def test_username_duplicado(self) -> None:
        await self.register()
        self.metrics.signups.clear()
        error = await self.failure_of(self.register(full_name="Outra Pessoa"))
        self.assertEqual((error.status_code, error.message), (409, "nome de usuario ja esta em uso"))
        self.assertEqual(self.metrics.signups, [("local", "failure")])
        self.assertEqual(len(self.store.customers), 1)
        self.assertEqual(len(self.hasher.hash_calls), 1)   # recusado ANTES de gastar um bcrypt

    async def test_cpf_duplicado_com_e_sem_mascara(self) -> None:
        await self.register(document_id=VALID_CPF)
        error = await self.failure_of(self.register(username="outro", document_id="11144477735"))
        self.assertEqual((error.status_code, error.message), (409, "CPF ja cadastrado"))

    async def test_cpf_duplicado(self) -> None:
        await self.register(document_id=VALID_CPF)
        self.metrics.signups.clear()
        error = await self.failure_of(self.register(username="outro", document_id=VALID_CPF))
        self.assertEqual((error.status_code, error.message), (409, "CPF ja cadastrado"))
        self.assertEqual(self.metrics.signups, [("local", "failure")])
        self.assertEqual(len(self.hasher.hash_calls), 1)   # recusado ANTES de gastar um bcrypt

    async def test_corrida_na_unicidade_vira_409_e_nao_500(self) -> None:
        """Duas requisições passam na checagem ao mesmo tempo; o banco recusa a segunda."""
        for kind, message in (("username", "nome de usuario ja esta em uso"), ("document", "CPF ja cadastrado")):
            with self.subTest(kind=kind):
                self.setUp()
                self.store.force_duplicate = kind
                error = await self.failure_of(self.register(document_id=VALID_CPF))
                self.assertEqual((error.status_code, error.message), (409, message))
                self.assertEqual(self.metrics.signups, [("local", "failure")])    # contado uma única vez
                self.assertEqual((self.store.customers, self.store.users, self.store.accounts), ({}, {}, []))

    async def test_senha_que_o_hash_nao_aceita_e_400(self) -> None:
        self.hasher.reject_passwords.add("senha\x00nula")
        error = await self.failure_of(self.register(password="senha\x00nula"))
        self.assertEqual((error.status_code, error.message), (400, "senha invalida"))

    async def test_falha_ao_criar_chave_pix_desfaz_cadastro(self) -> None:
        self.store.fail_on = "insert_pix_key"
        with self.assertLogs("aurora", level="ERROR"):
            error = await self.failure_of(self.register(document_id=VALID_CPF))
        self.assertEqual((error.status_code, error.message), (500, "erro interno"))
        self.assertEqual((self.store.customers, self.store.users, self.store.accounts, self.store.pix_keys), ({}, {}, [], []))

    async def test_falha_inesperada_desfaz_tudo(self) -> None:
        self.store.fail_on = "insert_customer"
        with self.assertLogs("aurora", level="ERROR") as logs:
            error = await self.failure_of(self.register())
        self.assertEqual((error.status_code, error.message), (500, "erro interno"))
        self.assertEqual(self.metrics.signups, [("local", "failure")])
        self.assertEqual((logs.records[0].event, "username" in logs.records[0].fields), ("signup_error", False))
        self.assertEqual(self.store.accounts, [])

    async def test_nao_segura_conexao_do_pool_durante_o_bcrypt(self) -> None:
        """Checagem e provisionamento usam conexões distintas; a sessão abre uma terceira após o hash."""
        await self.register()
        self.assertEqual(self.store.opened_repositories, 3)


class GoogleDisabledTests(AuthTestCase):
    google_enabled = False

    async def test_rotas_respondem_501_com_mensagens_distintas(self) -> None:
        self.assertFalse(self.service.google_enabled)
        with self.assertRaises(AppError) as ctx:
            self.service.google_authorization_url()
        self.assertEqual((ctx.exception.status_code, ctx.exception.message),
                         (501, "login com Google nao configurado neste ambiente (faltam credenciais OAuth)"))
        callback = await self.failure_of(self.service.google_callback(code="c", state="s", error=None))
        self.assertEqual((callback.status_code, callback.message), (501, "login com Google nao configurado neste ambiente"))


class GoogleTests(AuthTestCase):
    def state(self) -> str:
        return self.tokens.issue_state_token()

    def fragment(self, url: str) -> dict[str, list[str]]:
        return parse_qs(urlparse(url).fragment)

    async def test_url_de_autorizacao_carrega_um_state_valido(self) -> None:
        url = self.service.google_authorization_url()
        state = parse_qs(urlparse(url).query)["state"][0]
        self.tokens.verify_state_token(state)

    async def test_erro_do_google_redireciona_para_o_portal(self) -> None:
        with self.assertLogs("aurora", level="WARNING") as logs:
            url = await self.service.google_callback(code=None, state=None, error="access_denied")
        self.assertEqual(url, f"{PORTAL}/app.html?oauth_error=access_denied")
        self.assertEqual(logs.records[0].fields, {"result": "failure", "reason": "access_denied"})

    async def test_erro_com_caracteres_especiais_e_codificado(self) -> None:
        url = await self.service.google_callback(code=None, state=None, error="a b&c=d/é")
        self.assertEqual(url, f"{PORTAL}/app.html?oauth_error=a%20b%26c%3Dd%2F%C3%A9")

    async def test_state_invalido_nunca_chega_ao_google(self) -> None:
        past = TokenService(SECRET, now=lambda: time.time() - 3600)
        access = self.tokens.issue_access_token(user_id=1, customer_id=1, username="x")
        for bad in (None, "", "lixo", past.issue_state_token(), access, TokenService("outro").issue_state_token()):
            with self.subTest(state=bad), self.assertLogs("aurora", level="WARNING") as logs:
                url = await self.service.google_callback(code="c", state=bad, error=None)
            self.assertEqual(url, f"{PORTAL}/app.html?oauth_error=state_invalido")
            self.assertEqual(logs.records[0].fields["reason"], "state_invalido_ou_expirado")
        self.assertEqual(self.google.codes, [])

    async def test_primeiro_login_cria_titular_conta_e_conta_a_metrica(self) -> None:
        with self.assertLogs("aurora", level="INFO") as logs:
            url = await self.service.google_callback(code="codigo", state=self.state(), error=None)
        self.assertEqual(self.google.codes, ["codigo"])
        self.assertTrue(url.startswith(f"{PORTAL}/app.html#token="))
        fragment = self.fragment(url)
        self.assertEqual(fragment["name"], ["Pessoa Google"])
        claims = jwt.decode(fragment["token"][0], SECRET, algorithms=["HS256"])
        self.assertEqual(claims["username"], "pessoa@gmail.com")
        (user,) = self.store.users.values()
        self.assertEqual((user["auth_provider"], user["google_sub"], user["username"], user["password_hash"]),
                         ("google", "google-sub-1", None, None))
        self.assertEqual(self.store.accounts[0]["number"], "00006-6")
        self.assertEqual(self.metrics.signups, [("google", "success")])
        self.assertEqual(logs.records[-1].fields, {"result": "success", "newAccount": True})

    async def test_email_nao_verificado_nao_e_salvo_como_chave_pix(self) -> None:
        self.google.profile = GoogleProfile(
            sub="unverified", email="nao-verificado@example.test", name="Conta Sem Email Verificado",
            email_verified=False,
        )
        await self.service.google_callback(code="codigo", state=self.state(), error=None)
        (user,) = self.store.users.values()
        self.assertIsNone(user["email"])
        self.assertFalse(user["email_verified"])

    async def test_segundo_login_reaproveita_a_conta(self) -> None:
        await self.service.google_callback(code="c1", state=self.state(), error=None)
        self.metrics.signups.clear()
        with self.assertLogs("aurora", level="INFO") as logs:
            url = await self.service.google_callback(code="c2", state=self.state(), error=None)
        self.assertEqual((len(self.store.users), len(self.store.accounts)), (1, 1))
        self.assertEqual(self.metrics.signups, [])
        self.assertEqual(logs.records[-1].fields["newAccount"], False)
        self.assertEqual(self.fragment(url)["name"], ["Pessoa Google"])

    async def test_sem_nome_usa_o_email(self) -> None:
        self.google.profile = GoogleProfile(sub="s2", email="so.email@gmail.com", name=None, email_verified=True)
        url = await self.service.google_callback(code="c", state=self.state(), error=None)
        self.assertEqual(self.fragment(url)["name"], ["so.email@gmail.com"])

    async def test_nome_muito_longo_e_truncado_para_caber_na_coluna(self) -> None:
        self.google.profile = GoogleProfile(sub="s3", email="x@gmail.com", name="N" * 300, email_verified=True)
        await self.service.google_callback(code="c", state=self.state(), error=None)
        (customer,) = self.store.customers.values()
        self.assertEqual(len(customer["full_name"]), 120)

    async def test_falhas_viram_redirect_e_nunca_5xx(self) -> None:
        scenarios = {
            "google recusa o code": lambda: setattr(self.google, "error", RuntimeError("invalid_grant")),
            "banco indisponivel": lambda: setattr(self.store, "fail_on", "insert_customer"),
        }
        for name, break_it in scenarios.items():
            with self.subTest(name):
                self.setUp()
                break_it()
                with self.assertLogs("aurora", level="ERROR") as logs:
                    url = await self.service.google_callback(code="c", state=self.state(), error=None)
                self.assertEqual(url, f"{PORTAL}/app.html?oauth_error=falha_ao_autenticar")
                self.assertEqual(logs.records[0].event, "google_login_error")
                self.assertEqual(self.metrics.signups, [])

    async def test_sem_code_falha_sem_chamar_o_google(self) -> None:
        with self.assertLogs("aurora", level="ERROR"):
            url = await self.service.google_callback(code=None, state=self.state(), error=None)
        self.assertEqual(url, f"{PORTAL}/app.html?oauth_error=falha_ao_autenticar")
        self.assertEqual(self.google.codes, [])

    async def test_barra_final_no_portal_nao_duplica(self) -> None:
        service = AuthService(db=FakeDatabase(self.store), hasher=self.hasher, tokens=self.tokens,
                              metrics=self.metrics, google=self.google, portal_base_url=PORTAL + "/")
        url = await service.google_callback(code=None, state=None, error="x")
        self.assertEqual(url, f"{PORTAL}/app.html?oauth_error=x")


if __name__ == "__main__":
    unittest.main()
