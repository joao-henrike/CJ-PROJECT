"""Garantias adicionais do backend Python: equivalência de comportamento e endurecimentos."""

from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urlparse

import jwt
from aurora_testing import legacy_access_token, metric_value, unique_username

PASSWORD = "senhaSegura123"
JSON = {"content-type": "application/json"}


def signup(client, **overrides):
    body = {"fullName": "Cliente De Contrato", "username": unique_username(), "password": PASSWORD}
    body.update(overrides)
    return client.post("/signup", json=body)


# ------------------------------------------------------------------------------ tokens
def test_login_emite_token_com_as_claims_esperadas(client, jwt_secret):
    res = client.post("/login", json={"username": "cliente2", "password": "teste123"})
    claims = jwt.decode(res.json()["token"], jwt_secret, algorithms=["HS256"])
    assert claims["customerId"] == 2
    assert claims["username"] == "cliente2"
    assert isinstance(claims["sub"], str)
    assert claims["exp"] > claims["iat"]


def test_ids_do_cliente_sao_numeros_json(client):
    res = client.post("/login", json={"username": "cliente1", "password": "teste123"})
    assert type(res.json()["customer"]["id"]) is int


# ------------------------------------------------------------ entrada malformada/extrema
def test_json_malformado_retorna_400_em_json_e_nao_html(client):
    res = client.post("/login", content=b"{", headers=JSON)
    assert res.status_code == 400
    assert res.headers["content-type"].startswith("application/json")
    assert "error" in res.json()


def test_content_type_diferente_de_json_cai_na_validacao_de_campos(client):
    res = client.post(
        "/login",
        content="username=cliente1&password=teste123",
        headers={"content-type": "application/x-www-form-urlencoded"},
    )
    assert res.status_code == 400
    assert res.json() == {"error": "username e password sao obrigatorios"}


def test_tipos_invalidos_no_login_retornam_400_e_nao_500(client):
    bodies = [
        {"username": 123, "password": "x"},
        {"username": ["a"], "password": {"b": 1}},
        {"username": "cliente1", "password": 12345678},
    ]
    for body in bodies:
        assert client.post("/login", json=body).status_code == 400, body


def test_corpo_acima_de_100kib_retorna_413(client):
    res = client.post("/login", content=b'{"username":"' + b"a" * (101 * 1024) + b'"}', headers=JSON)
    assert res.status_code == 413
    assert res.json() == {"error": "payload muito grande"}


def test_signup_respeita_os_tamanhos_das_colunas_com_400_em_vez_de_500(client):
    cases = {
        "fullName": ("x" * 121, "fullName deve ter no maximo 120 caracteres"),
        "username": ("u" * 61, "username deve ter no maximo 60 caracteres"),
        "documentId": ("1" * 21, "CPF invalido"),
    }
    for field, (value, message) in cases.items():
        res = signup(client, **{field: value})
        assert (res.status_code, res.json()) == (400, {"error": message}), field


def test_signup_com_documento_que_nao_e_texto_retorna_cpf_invalido(client):
    assert signup(client, documentId=11144477735).json() == {"error": "CPF invalido"}


# ---------------------------------------------------------------------------- concorrência
def test_signups_simultaneos_com_o_mesmo_username_geram_um_201_e_o_resto_409_nunca_500(client):
    username = unique_username()

    def attempt(_):
        return signup(client, username=username).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = sorted(pool.map(attempt, range(4)))
    assert statuses == [201, 409, 409, 409]


# ----------------------------------------------------------------------------- métricas
def test_contadores_de_negocio_incrementam(client):
    before = client.get("/metrics").text
    client.post("/login", json={"username": "cliente1", "password": "errada"})
    client.post("/login", json={"username": "cliente1", "password": "teste123"})
    client.post("/login", json={})  # campos ausentes também conta como falha
    signup(client)
    signup(client, password="123")  # senha curta: falha contada
    client.post("/signup", json={})  # campos ausentes: NÃO conta (como no Node)
    after = client.get("/metrics").text

    def delta(name: str, **labels: str) -> float:
        return metric_value(after, name, **labels) - metric_value(before, name, **labels)

    assert delta("bank_login_attempts_total", result="failure") == 2
    assert delta("bank_login_attempts_total", result="success") == 1
    assert delta("bank_signups_total", provider="local", result="success") == 1
    assert delta("bank_signups_total", provider="local", result="failure") == 1


def test_metricas_http_usam_a_rota_e_um_rotulo_fixo_para_404(client):
    client.post("/login", json={})
    client.get("/rota-aleatoria-abc123")
    text = client.get("/metrics").text
    assert metric_value(
        text, "bank_http_requests_total", servico="auth-service", rota="/login", metodo="POST", status="400"
    ) >= 1
    assert metric_value(text, "bank_http_requests_total", rota="unmatched", status="404") >= 1
    assert "/rota-aleatoria-abc123" not in text, "path cru em label = cardinalidade ilimitada"


def test_health_tambem_e_contado_nas_metricas_http(client):
    client.get("/health")
    text = client.get("/metrics").text
    assert metric_value(text, "bank_http_requests_total", rota="/health", metodo="GET", status="200") >= 1


def test_metricas_de_runtime_estao_presentes(client):
    text = client.get("/metrics").text
    assert "process_resident_memory_bytes" in text
    assert "python_info" in text


# ----------------------------------------------------------------------- erros e rotas
def test_metodo_errado_em_rota_existente_retorna_404_como_o_express(client):
    res = client.get("/login")
    assert (res.status_code, res.json()) == (404, {"error": "rota nao encontrada"})


def test_docs_nao_sao_expostos(client):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404, path


# --------------------------------------------------------------------- OAuth: state/CSRF
def test_google_callback_rejeita_access_token_usado_como_state(google_client, jwt_secret):
    """Mesmo segredo e assinatura válida, mas não é um `state` (falta purpose=oauth_state)."""
    token = legacy_access_token(1, "cliente1", jwt_secret)
    res = google_client.get("/google/callback", params={"code": "x", "state": token})
    assert res.status_code == 302
    assert "oauth_error=state_invalido" in res.headers["location"]


def test_google_callback_com_erro_codifica_o_valor_na_url(google_client):
    res = google_client.get("/google/callback", params={"error": "a b&c"})
    assert res.headers["location"].endswith("/app.html?oauth_error=a%20b%26c")


def test_google_callback_sem_code_mas_com_state_valido_nao_vira_500(google_client):
    start = google_client.get("/google")
    location = start.headers["location"]
    state = parse_qs(urlparse(location).query)["state"][0]
    # Os testes falam diretamente com o serviço, sem o rewrite /api/auth do gateway.
    # Ajusta o path do cookie no cliente para simular o callback após o proxy.
    google_client.cookies.set("_oauth_state", start.cookies["_oauth_state"], path="/")
    res = google_client.get("/google/callback", params={"state": state})
    assert res.status_code == 302
    assert "oauth_error=falha_ao_autenticar" in res.headers["location"]
