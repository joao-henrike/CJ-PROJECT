"""Fluxo do login com Google COM credenciais configuradas (portado de `google-oauth.test.js`).

Não faz o handshake real com o Google (exigiria um humano na tela de consentimento).
Testa o que dá para automatizar e mais importa para segurança: a URL de autorização
e a rejeição de `state` ausente, forjado, expirado ou de outro segredo (proteção CSRF).
"""

import time
from urllib.parse import parse_qs, urlparse

import jwt

CLIENT_ID = "teste-client-id.apps.googleusercontent.com"
CALLBACK_URL = "http://localhost:8080/api/auth/google/callback"


def query_of(url: str) -> dict[str, list[str]]:
    return parse_qs(urlparse(url).query)


def test_get_health_reflete_que_o_google_oauth_esta_habilitado_quando_configurado(google_client):
    assert google_client.get("/health").json()["googleOauth"] is True


def test_get_google_redireciona_para_o_google_com_os_parametros_corretos(google_client):
    res = google_client.get("/google")
    assert res.status_code == 302
    location = urlparse(res.headers["location"])
    assert location.hostname == "accounts.google.com"
    params = query_of(res.headers["location"])
    assert params["client_id"] == [CLIENT_ID]
    assert params["redirect_uri"] == [CALLBACK_URL]
    assert "email" in params["scope"][0]
    assert params["state"][0], "deve incluir um state para protecao CSRF"


def test_cada_chamada_a_get_google_gera_um_state_diferente_nao_reutilizavel(google_client):
    s1 = query_of(google_client.get("/google").headers["location"])["state"][0]
    s2 = query_of(google_client.get("/google").headers["location"])["state"][0]
    assert s1 != s2


def test_callback_rejeita_state_valido_quando_o_cookie_do_navegador_falta(google_client):
    state = query_of(google_client.get("/google").headers["location"])["state"][0]
    google_client.cookies.clear()
    res = google_client.get("/google/callback", params={"code": "nao-usar", "state": state})
    assert res.status_code == 302
    assert "oauth_error=state_invalido" in res.headers["location"]


def test_callback_rejeita_cookie_state_diferente(google_client):
    state = query_of(google_client.get("/google").headers["location"])["state"][0]
    res = google_client.get(
        "/google/callback", params={"code": "nao-usar", "state": state}, cookies={"_oauth_state": "outro-state"}
    )
    assert res.status_code == 302
    assert "oauth_error=state_invalido" in res.headers["location"]


def test_get_google_callback_sem_state_retorna_redirect_de_erro_nunca_500(google_client):
    res = google_client.get("/google/callback", params={"code": "qualquer"})
    assert res.status_code == 302
    assert "oauth_error=" in res.headers["location"]


def test_get_google_callback_com_state_forjado_invalido_retorna_redirect_de_erro(google_client):
    res = google_client.get(
        "/google/callback", params={"code": "qualquer", "state": "valor-forjado-que-nao-e-um-jwt-valido"}
    )
    assert res.status_code == 302
    assert "oauth_error=state_invalido" in res.headers["location"]


def test_get_google_callback_com_state_expirado_ou_de_outro_segredo_retorna_redirect_de_erro(google_client):
    state = jwt.encode(
        {"purpose": "oauth_state", "exp": int(time.time()) + 300}, "segredo-errado", algorithm="HS256"
    )
    res = google_client.get("/google/callback", params={"code": "qualquer", "state": state})
    assert res.status_code == 302
    assert "oauth_error=state_invalido" in res.headers["location"]


def test_get_google_callback_repassa_erro_que_o_proprio_google_retornou(google_client):
    res = google_client.get("/google/callback", params={"error": "access_denied"})
    assert res.status_code == 302
    assert res.headers["location"] == "http://localhost:8080/app.html?oauth_error=access_denied"
