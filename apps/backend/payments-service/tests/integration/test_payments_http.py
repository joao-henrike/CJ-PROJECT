"""Contratos HTTP do payments-service. NÃO precisa de banco: o accounts-api é simulado.

O serviço não tinha testes no Node; estes fixam o comportamento do `index.js` original
(ordem das validações, repasse do JWT e do status do upstream, 502 em falha de rede).
"""

import json
from uuid import uuid4

import httpx
from aurora_testing import metric_value
from fastapi.testclient import TestClient

from payments_service.main import create_app
from payments_service.settings import PaymentsSettings

AUTH = {"Authorization": "Bearer jwt-do-cliente"}
BODY = {"billerName": "Companhia de Água (fictícia)", "amountCents": 4500}
UPSTREAM_OK = {"transactionId": 42, "status": "success", "amountCents": 4500, "createdAt": "2026-09-15T03:29:00.123Z"}


class FakeAccountsApi:
    """Registra o que o payments-service enviou e responde como o accounts-api."""

    def __init__(self, handler=None):
        self.requests: list[httpx.Request] = []
        self._handler = handler or (lambda request: httpx.Response(201, json=UPSTREAM_OK))

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self._handler(request)


def build(accounts: FakeAccountsApi, **settings) -> TestClient:
    settings.setdefault("billers_account_number", "BILLERS-0")
    config = PaymentsSettings(accounts_api_url="http://accounts-api:3000", **settings)
    app = create_app(config, transport=httpx.MockTransport(accounts))
    return TestClient(app, raise_server_exceptions=False)


def pay(client: TestClient, body=BODY, headers=AUTH, *, idempotency_key=None):
    request_headers = dict(headers)
    if "Authorization" in request_headers:
        request_headers["Idempotency-Key"] = idempotency_key or str(uuid4())
    return client.post("/create", json=body, headers=request_headers)


def test_pagamento_com_sucesso_responde_201_com_o_corpo_do_accounts_api_mais_billername():
    accounts = FakeAccountsApi()
    with build(accounts) as client:
        res = pay(client)
    assert res.status_code == 201
    assert res.json() == {**UPSTREAM_OK, "billerName": "Companhia de Água (fictícia)"}
    assert list(res.json()) == ["transactionId", "status", "amountCents", "createdAt", "billerName"]


def test_repassa_o_jwt_sem_alteracao_e_paga_para_a_conta_de_billers():
    accounts = FakeAccountsApi()
    with build(accounts) as client:
        pay(client)
    (request,) = accounts.requests
    assert (request.method, request.url.path) == ("POST", "/transfers")
    assert request.headers["authorization"] == "Bearer jwt-do-cliente"
    assert request.headers["content-type"] == "application/json"
    assert request.headers["idempotency-key"]
    assert request.headers["x-aurora-idempotency-scope"] == "payment"
    assert len(request.headers["x-aurora-idempotency-context"]) == 64
    assert json.loads(request.content) == {"destIdentifier": "BILLERS-0", "amountCents": 4500}


def test_conta_de_billers_e_configuravel():
    accounts = FakeAccountsApi()
    with build(accounts, billers_account_number="BILLERS-9") as client:
        pay(client)
    assert json.loads(accounts.requests[0].content)["destIdentifier"] == "BILLERS-9"


def test_url_do_accounts_api_com_prefixo_de_caminho_e_respeitada():
    accounts = FakeAccountsApi()
    config = PaymentsSettings(accounts_api_url="http://gateway/interno/accounts")
    with TestClient(create_app(config, transport=httpx.MockTransport(accounts))) as client:
        pay(client)
    assert accounts.requests[0].url.path == "/interno/accounts/transfers"


def test_sem_authorization_retorna_401_e_nao_chama_o_accounts_api():
    accounts = FakeAccountsApi()
    with build(accounts) as client:
        res = client.post("/create", json=BODY)
    assert (res.status_code, res.json()) == (401, {"error": "token ausente"})
    assert accounts.requests == []


def test_authorization_e_checado_antes_do_payload():
    with build(FakeAccountsApi()) as client:
        assert client.post("/create", json={}).status_code == 401


def test_sem_idempotency_key_retorna_400_e_nao_chama_o_accounts_api():
    accounts = FakeAccountsApi()
    with build(accounts) as client:
        res = client.post("/create", json=BODY, headers=AUTH)
    assert (res.status_code, res.json()) == (
        400,
        {"error": "Idempotency-Key obrigatoria para esta operacao"},
    )
    assert accounts.requests == []


def test_payload_invalido_retorna_400_e_nao_chama_o_accounts_api():
    accounts = FakeAccountsApi()
    invalid = [
        {},
        {"billerName": "Luz"},
        {"amountCents": 100},
        {"billerName": "", "amountCents": 100},
        {"billerName": "Luz", "amountCents": 0},
        {"billerName": "Luz", "amountCents": -1},
        {"billerName": "Luz", "amountCents": 1.5},
        {"billerName": "Luz", "amountCents": "100"},
        {"billerName": 7, "amountCents": 100},
        {"billerName": "x" * 121, "amountCents": 100},
    ]
    with build(accounts) as client:
        for body in invalid:
            res = pay(client, body)
            assert res.status_code == 400, body
            assert res.json() == {"error": "billerName e amountCents (inteiro positivo, em centavos) sao obrigatorios"}
    assert accounts.requests == []


def test_status_e_mensagem_do_accounts_api_sao_repassados_ao_cliente():
    for status, message in (
        (401, "token invalido ou expirado"),
        (404, "conta de origem ou destino nao encontrada"),
        (422, "saldo insuficiente"),
        (500, "erro interno"),
    ):
        accounts = FakeAccountsApi(lambda request, s=status, m=message: httpx.Response(s, json={"error": m}))
        with build(accounts) as client:
            res = pay(client)
        assert (res.status_code, res.json()) == (status, {"error": message})


def test_erro_do_accounts_api_sem_mensagem_usa_o_texto_padrao():
    accounts = FakeAccountsApi(lambda request: httpx.Response(503, json={}))
    with build(accounts) as client:
        res = pay(client)
    assert (res.status_code, res.json()) == (503, {"error": "falha ao processar pagamento"})


def test_accounts_api_inacessivel_retorna_502():
    def refuse(request):
        raise httpx.ConnectError("connection refused")

    with build(FakeAccountsApi(refuse)) as client:
        res = pay(client)
    assert (res.status_code, res.json()) == (502, {"error": "accounts-api indisponivel"})


def test_accounts_api_lento_estoura_o_prazo_e_retorna_502():
    def slow(request):
        raise httpx.ReadTimeout("lento demais")

    with build(FakeAccountsApi(slow)) as client:
        assert pay(client).status_code == 502


def test_resposta_do_accounts_api_que_nao_e_json_retorna_502():
    accounts = FakeAccountsApi(lambda request: httpx.Response(502, text="<html>Bad Gateway</html>"))
    with build(accounts) as client:
        res = pay(client)
    assert (res.status_code, res.json()) == (502, {"error": "accounts-api indisponivel"})


def test_json_malformado_retorna_400_e_corpo_grande_413():
    with build(FakeAccountsApi()) as client:
        bad = client.post("/create", content=b"{", headers={**AUTH, "content-type": "application/json"})
        big = client.post(
            "/create",
            content=b'{"x":"' + b"a" * (101 * 1024) + b'"}',
            headers={**AUTH, "content-type": "application/json"},
        )
    assert bad.status_code == 400
    assert (big.status_code, big.json()) == (413, {"error": "payload muito grande"})


def test_health_e_rotas_desconhecidas():
    with build(FakeAccountsApi()) as client:
        assert client.get("/health").json() == {"status": "ok", "service": "payments-service"}
        assert client.get("/nao-existe").json() == {"error": "rota nao encontrada"}
        assert client.get("/create").json() == {"error": "rota nao encontrada"}  # método errado: 404 como o Express
        assert client.get("/docs").status_code == 404


def test_metricas_de_negocio_e_http():
    outcomes = [
        (lambda r: httpx.Response(201, json=UPSTREAM_OK), AUTH, BODY),  # success
        (lambda r: httpx.Response(422, json={"error": "saldo insuficiente"}), AUTH, BODY),  # failed (upstream)
        (lambda r: httpx.Response(201, json=UPSTREAM_OK), {}, BODY),  # failed (401)
        (lambda r: httpx.Response(201, json=UPSTREAM_OK), AUTH, {}),  # failed (400)
    ]
    accounts = FakeAccountsApi()
    with build(accounts) as client:
        for handler, headers, body in outcomes:
            accounts._handler = handler
            client.post("/create", json=body, headers=headers)
        text = client.get("/metrics").text
    assert metric_value(text, "bank_payments_total", status="success") == 1
    assert metric_value(text, "bank_payments_total", status="failed") == 3
    assert (
        metric_value(
            text, "bank_http_requests_total", servico="payments-service", rota="/create", metodo="POST", status="201"
        )
        == 1
    )
    assert metric_value(text, "bank_http_requests_total", rota="/create", status="422") == 1
