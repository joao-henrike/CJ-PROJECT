"""Contratos HTTP do auth-service contra Postgres real.

Portado de `test/auth.test.js` (Node). Os 4 testes de `isValidCPF` do original são
puramente unitários e vivem em `tests/unit/test_cpf.py`. Diferenças deliberadas:
usernames e CPFs são únicos por execução, então a suíte pode rodar várias vezes
no mesmo banco (no original, o CPF fixo só funcionava em banco recém-criado).
"""

import re

from aurora_testing import unique_cpf, unique_username

PASSWORD = "senhaSegura123"


def signup(client, **overrides):
    body = {"fullName": "Cliente Novo De Teste", "username": unique_username(), "password": PASSWORD}
    body.update(overrides)
    return client.post("/signup", json=body)


# ------------------------------------------------------------------ cadastro (signup)
def test_post_signup_cria_cliente_novo_conta_com_saldo_zero_e_retorna_token(client):
    username = unique_username()
    res = signup(client, username=username)

    assert res.status_code == 201
    body = res.json()
    assert body["token"]
    assert body["customer"]["fullName"] == "Cliente Novo De Teste"
    assert re.fullmatch(r"\d{5}-\d", body["account"]["accountNumber"])

    # o cliente recém-criado já consegue logar
    login = client.post("/login", json={"username": username, "password": PASSWORD})
    assert login.status_code == 200


def test_post_signup_aceita_cpf_ficticio_valido_opcionalmente(client):
    assert signup(client, fullName="Cliente Com CPF", documentId=unique_cpf()).status_code == 201


def test_post_signup_rejeita_cpf_com_digito_verificador_invalido(client):
    res = signup(client, documentId="111.444.777-99")
    assert res.status_code == 400
    assert res.json() == {"error": "CPF invalido"}


def test_post_signup_rejeita_senha_curta(client):
    res = signup(client, password="123")
    assert res.status_code == 400
    assert res.json() == {"error": "a senha deve ter no minimo 8 caracteres"}


def test_post_signup_rejeita_campos_obrigatorios_ausentes(client):
    res = client.post("/signup", json={"username": unique_username()})
    assert res.status_code == 400
    assert res.json() == {"error": "fullName, username e password sao obrigatorios"}


def test_post_signup_rejeita_username_duplicado_409(client):
    username = unique_username()
    assert signup(client, fullName="Primeiro", username=username).status_code == 201

    second = signup(client, fullName="Segundo", username=username, password="outraSenha123")
    assert second.status_code == 409
    assert second.json() == {"error": "nome de usuario ja esta em uso"}


def test_post_signup_rejeita_cpf_duplicado_409(client):
    cpf = unique_cpf()  # CPF fictício válido, único nesta execução
    assert signup(client, fullName="Dono do CPF", documentId=cpf).status_code == 201

    second = signup(client, fullName="Outro", documentId=cpf)
    assert second.status_code == 409
    assert second.json() == {"error": "CPF ja cadastrado"}


# ---------------------------------------------------------- login com Google desativado
def test_get_google_sem_credenciais_configuradas_retorna_501_nao_derruba_o_servico(client):
    res = client.get("/google")
    assert res.status_code == 501
    assert res.json() == {"error": "login com Google nao configurado neste ambiente (faltam credenciais OAuth)"}


def test_get_google_callback_sem_credenciais_configuradas_retorna_501(client):
    res = client.get("/google/callback", params={"code": "x", "state": "y"})
    assert res.status_code == 501
    assert res.json() == {"error": "login com Google nao configurado neste ambiente"}


def test_get_health_informa_se_o_login_com_google_esta_habilitado(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["googleOauth"] is False


# --------------------------------------------------------------------------- login
def test_post_login_credenciais_validas_retornam_token_e_dados_do_cliente(client):
    res = client.post("/login", json={"username": "cliente1", "password": "teste123"})
    assert res.status_code == 200
    assert res.json()["token"], "deveria retornar um token JWT"
    assert res.json()["customer"]["fullName"] == "Cliente Teste Um"
    assert res.json()["customer"]["id"] == 1


def test_post_login_senha_errada_retorna_401(client):
    res = client.post("/login", json={"username": "cliente1", "password": "senha_errada"})
    assert res.status_code == 401
    assert "token" not in res.json()
    assert res.json() == {"error": "credenciais invalidas"}


def test_post_login_usuario_inexistente_tambem_retorna_401_mesma_resposta_de_senha_errada(client):
    wrong_password = client.post("/login", json={"username": "cliente1", "password": "senha_errada"})
    unknown_user = client.post("/login", json={"username": "nao_existe", "password": "qualquer"})
    assert unknown_user.status_code == 401
    assert unknown_user.json() == wrong_password.json()


def test_post_login_username_ausente_retorna_400(client):
    res = client.post("/login", json={"password": "teste123"})
    assert res.status_code == 400
    assert res.json() == {"error": "username e password sao obrigatorios"}


def test_post_login_password_ausente_retorna_400(client):
    assert client.post("/login", json={"username": "cliente1"}).status_code == 400


def test_put_password_altera_senha_com_token_valido(client):
    username = unique_username()
    created = signup(client, username=username)
    token = created.json()["token"]
    changed = client.put(
        "/password",
        headers={"Authorization": "Bearer " + token},
        json={"currentPassword": PASSWORD, "newPassword": "novaSenha456"},
    )
    assert changed.status_code == 200
    assert changed.json() == {"status": "ok"}
    assert client.post("/login", json={"username": username, "password": PASSWORD}).status_code == 401
    assert client.post("/login", json={"username": username, "password": "novaSenha456"}).status_code == 200


def test_put_password_exige_token(client):
    response = client.put("/password", json={"currentPassword": PASSWORD, "newPassword": "novaSenha456"})
    assert response.status_code == 401


# ----------------------------------------------------------------- infraestrutura
def test_get_health_retorna_status_ok_quando_o_banco_esta_acessivel(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert res.json()["service"] == "auth-service"


def test_get_metrics_expoe_as_metricas_prometheus_esperadas(client):
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "bank_login_attempts_total" in res.text
    assert "bank_http_requests_total" in res.text
    assert "bank_http_request_duration_seconds" in res.text


def test_rota_inexistente_retorna_404(client):
    res = client.get("/rota-que-nao-existe")
    assert res.status_code == 404
    assert res.json() == {"error": "rota nao encontrada"}
