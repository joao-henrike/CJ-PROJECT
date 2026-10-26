"""Garantias adicionais do backend Python: equivalência de formato e endurecimentos.

Rodam depois de `test_accounts.py` (ordem alfabética) e usam T1/T5 (saldos altos) para
não interferir nos cenários de saldo baixo (T4).
"""

import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import jwt
from aurora_common.security import TokenService
from aurora_testing import legacy_access_token, metric_value, node_style_token

from tests.integration.conftest import BILLERS, JWT_SECRET, T1, T2, T4, T5, auth, balance_of, transfer

JSON = {"content-type": "application/json"}
JS_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
FAR = int(time.time()) + 3600


# ---------------------------------------------------------------- concorrência / deadlock
def test_retry_com_a_mesma_idempotency_key_nao_duplica_debito(client):
    key = "idem-" + uuid.uuid4().hex
    before = balance_of(client, T1)
    headers = {**auth(T1), "Idempotency-Key": key}
    payload = {"destIdentifier": "00002-2", "amountCents": 137}

    first = client.post("/transfers", headers=headers, json=payload)
    second = client.post("/transfers", headers=headers, json=payload)
    assert first.status_code == second.status_code == 201
    assert first.json()["transactionId"] == second.json()["transactionId"]
    assert balance_of(client, T1) == before - 137

    different = client.post("/transfers", headers=headers, json={**payload, "amountCents": 138})
    assert different.status_code == 409
    assert balance_of(client, T1) == before - 137


def test_tentativa_falha_nao_e_exposta_ao_destinatario(client):
    failed_response = transfer(client, T4, "00001-1", 999999999)
    assert failed_response.status_code == 422
    receiver = client.get("/transactions", headers=auth(T1), params={"limit": 100}).json()["items"]
    assert not any(item["status"] == "failed" and item["direction"] == "in" for item in receiver)
    sender = client.get("/transactions", headers=auth(T4), params={"limit": 100}).json()["items"]
    own_attempt = next(item for item in sender if item["status"] == "failed")
    assert (own_attempt["direction"], own_attempt["counterparty"]) == ("out", "00001-1")
    assert client.get(f"/transactions/{own_attempt['id']}", headers=auth(T1)).status_code == 404


def test_transferencias_cruzadas_simultaneas_nao_geram_deadlock(client):
    """A->B e B->A ao mesmo tempo. No Node (origem e depois destino) isso podia travar uma na outra."""
    b1, b5 = balance_of(client, T1), balance_of(client, T5)
    jobs = [(T1, "00005-5", 10), (T5, "00001-1", 7)] * 15

    with ThreadPoolExecutor(max_workers=12) as pool:
        statuses = list(pool.map(lambda job: transfer(client, *job).status_code, jobs))

    assert statuses == [201] * 30, "nenhuma transferência pode falhar com 500 por deadlock"
    assert balance_of(client, T1) == b1 - 15 * 10 + 15 * 7
    assert balance_of(client, T5) == b5 + 15 * 10 - 15 * 7


# -------------------------------------------------------------- entrada extrema / tipos
def test_valores_gigantes_ou_de_tipo_errado_retornam_400(client):
    for amount in (10**30, 2**63, 1.5, "100", True, None, [1], {"a": 1}):
        res = client.post("/transfers", headers=auth(T1), json={"destIdentifier": "00002-2", "amountCents": amount})
        assert res.status_code == 400, amount


def test_destino_que_nao_e_texto_retorna_400(client):
    for dest in (123, ["00002-2"], None, True, {"a": 1}):
        res = client.post("/transfers", headers=auth(T1), json={"destIdentifier": dest, "amountCents": 100})
        assert res.status_code == 400, dest


def test_valor_inteiro_escrito_como_decimal_em_json_e_aceito_como_no_javascript(client):
    for literal in (b"100.0", b"1e2"):
        body = b'{"destIdentifier":"00002-2","amountCents":' + literal + b"}"
        res = client.post("/transfers", headers={**auth(T1), **JSON}, content=body)
        assert res.status_code == 201, literal
        assert res.json()["amountCents"] == 100


def test_valor_maximo_de_bigint_com_saldo_insuficiente_registra_a_falha_sem_estourar(client):
    res = transfer(client, T4, "00001-1", 2**63 - 1)
    assert res.status_code == 422
    last = client.get("/transactions", headers=auth(T4), params={"limit": 1}).json()["items"][0]
    assert (last["status"], last["failureReason"], last["amountCents"]) == ("failed", "saldo_insuficiente", 2**63 - 1)


def test_json_malformado_retorna_400_em_json_e_corpo_grande_413(client):
    bad = client.post("/transfers", headers={**auth(T1), **JSON}, content=b"{")
    assert bad.status_code == 400
    assert bad.headers["content-type"].startswith("application/json")
    big = client.post("/transfers", headers={**auth(T1), **JSON}, content=b'{"x":"' + b"a" * (101 * 1024) + b'"}')
    assert (big.status_code, big.json()) == (413, {"error": "payload muito grande"})


def test_content_type_diferente_de_json_cai_na_validacao_do_payload(client):
    res = client.post("/transfers", headers={**auth(T1), "content-type": "text/plain"}, content=b'{"destIdentifier":"00002-2"}')
    assert res.status_code == 400
    assert res.json() == {"error": "destIdentifier e amountCents (inteiro positivo, em centavos) sao obrigatorios"}


# -------------------------------------------------------------------------- autenticação
def test_tokens_invalidos_retornam_401(client):
    now = int(time.time())
    forged = {
        "sem exp": node_style_token({"customerId": 1}, JWT_SECRET),
        "alg none": jwt.encode({"customerId": 1, "exp": FAR}, "", algorithm="none"),
        "HS512": node_style_token({"customerId": 1, "exp": FAR}, JWT_SECRET, "HS512"),
        "expirado": legacy_access_token(1, "x", JWT_SECRET, issued_at=now - 7200),
        "outro segredo": legacy_access_token(1, "x", "outro-segredo-qualquer-com-tamanho-ok"),
        "customerId texto": node_style_token({"customerId": "1", "exp": FAR}, JWT_SECRET),
        "state do OAuth": TokenService(JWT_SECRET).issue_state_token(),
    }
    for name, token in forged.items():
        res = client.get("/balance/me", headers=auth(token))
        assert (res.status_code, res.json()) == (401, {"error": "token invalido ou expirado"}), name


def test_token_legado_com_iat_no_futuro_por_desvio_de_relogio_e_aceito(client):
    token = legacy_access_token(1, "cliente1", JWT_SECRET, issued_at=int(time.time()) + 120)
    assert client.get("/balance/me", headers=auth(token)).status_code == 200


def test_esquema_do_authorization_nao_e_conferido_como_sempre_foi_no_node(client):
    assert client.get("/balance/me", headers={"Authorization": f"Token {T1}"}).status_code == 200
    assert client.get("/balance/me", headers={"Authorization": T1}).json() == {"error": "token ausente"}
    assert client.get("/balance/me", headers={"Authorization": "Bearer"}).json() == {"error": "token ausente"}


def test_token_valido_de_cliente_sem_conta_retorna_404(client):
    token = legacy_access_token(999_999, "fantasma", JWT_SECRET)
    res = client.get("/balance/me", headers=auth(token))
    assert (res.status_code, res.json()) == (404, {"error": "conta nao encontrada"})


# ------------------------------------------------------------------------ formato do JSON
def test_datas_saem_no_formato_do_date_toisostring_do_javascript(client):
    receipt = transfer(client, T1, "00002-2", 100).json()
    tx_id = receipt["transactionId"]
    dates = [
        receipt["createdAt"],
        client.get("/me", headers=auth(T1)).json()["customerSince"],
        client.get(f"/transactions/{tx_id}", headers=auth(T1)).json()["createdAt"],
        *[i["createdAt"] for i in client.get("/transactions", headers=auth(T1)).json()["items"]],
    ]
    assert dates and all(JS_ISO.fullmatch(d) for d in dates), dates


def test_ids_e_valores_sao_numeros_json_nao_strings(client):
    tx = transfer(client, T1, "00002-2", 100).json()
    balance = client.get("/balance/me", headers=auth(T1)).json()
    profile = client.get("/me", headers=auth(T1)).json()
    item = client.get("/transactions", headers=auth(T1)).json()["items"][0]
    for value in (tx["transactionId"], tx["amountCents"], balance["id"], balance["balanceCents"],
                  profile["customerId"], profile["account"]["id"], item["id"], item["amountCents"]):
        assert type(value) is int, value


def test_campos_nulos_continuam_presentes_no_json(client):
    item = client.get("/transactions", headers=auth(T1)).json()["items"][0]
    assert "failureReason" in item
    assert set(item) == {"id", "direction", "kind", "status", "failureReason", "amountCents", "counterparty", "createdAt"}


def test_extrato_vem_do_mais_recente_para_o_mais_antigo(client):
    for _ in range(3):
        transfer(client, T1, "00002-2", 10)
    items = client.get("/transactions", headers=auth(T1), params={"limit": 10}).json()["items"]
    assert [i["createdAt"] for i in items] == sorted((i["createdAt"] for i in items), reverse=True)
    assert [i["id"] for i in items] == sorted((i["id"] for i in items), reverse=True)


def test_comprovante_de_pagamento_mostra_o_beneficiario_persistido(client):
    res = client.post(
        "/transfers", headers=auth(T1),
        json={"destIdentifier": BILLERS, "amountCents": 100, "billerName": "Companhia de Água"},
    )
    assert res.status_code == 201
    tx_id = res.json()["transactionId"]
    body = client.get(f"/transactions/{tx_id}", headers=auth(T1)).json()
    assert body["to"]["holderName"] == "Pagamento de contas"
    assert body["billerName"] == "Companhia de Água"
    assert list(body) == ["id", "direction", "kind", "status", "failureReason", "amountCents", "createdAt", "billerName", "from", "to"]


# ------------------------------------------------------------------- parâmetros lenientes
def test_limit_e_offset_invalidos_nunca_geram_erro(client):
    cases = [
        ({"limit": "abc"}, 25, 0), ({"limit": "0"}, 25, 0), ({"limit": "500"}, 100, 0), ({"limit": "-3"}, 1, 0),
        ({"offset": "-9"}, 25, 0), ({"offset": "abc"}, 25, 0), ({"limit": "3.7"}, 3, 0), ({"limit": "1e1"}, 10, 0),
        ({"limit": "5", "offset": "2"}, 5, 2), ({"offset": "99999999999999999999"}, 25, 2**31 - 1),
    ]
    for params, limit, offset in cases:
        res = client.get("/transactions", headers=auth(T1), params=params)
        assert res.status_code == 200, params
        assert (res.json()["limit"], res.json()["offset"]) == (limit, offset), params


def test_kind_desconhecido_e_ignorado(client):
    everything = client.get("/transactions", headers=auth(T1)).json()["total"]
    assert client.get("/transactions", headers=auth(T1), params={"kind": "foo"}).json()["total"] == everything


def test_lookup_aceita_o_identificador_codificado_como_o_frontend_envia(client):
    for path in ("/lookup/cliente2%40aurora.test", "/lookup/000.000.002-02", "/lookup/00002-2"):
        res = client.get(path, headers=auth(T1))
        assert (res.status_code, res.json()["accountNumber"]) == (200, "00002-2"), path


def test_pix_por_cpf_funciona_na_transferencia(client):
    assert transfer(client, T1, "000.000.005-05", 100).status_code == 201


# ----------------------------------------------------------------------------- métricas
def test_contador_de_transferencias_acompanha_cada_desfecho(client):
    before = client.get("/metrics").text
    assert transfer(client, T1, "00002-2", 10).status_code == 201                            # success
    assert transfer(client, T4, "00001-1", 99_999_999).status_code == 422                    # failed (saldo)
    assert transfer(client, T1, "00099-9", 10).status_code == 404                            # failed (inexistente)
    assert transfer(client, T1, "00001-1", 10).status_code == 400                            # failed (mesma conta)
    assert client.post("/transfers", headers=auth(T1), json={}).status_code == 400           # failed (payload)
    after = client.get("/metrics").text

    def delta(status: str) -> float:
        return metric_value(after, "bank_transfers_total", status=status) - metric_value(
            before, "bank_transfers_total", status=status
        )

    assert (delta("success"), delta("failed")) == (1, 4)


def test_metricas_http_usam_rotas_no_estilo_express_e_rotulo_fixo_para_404(client):
    client.get("/lookup/00002-2", headers=auth(T1))
    client.get("/transactions/1", headers=auth(T1))
    client.get("/balance/me")  # 401: a rota casou, então o label é a rota
    client.get("/caminho-aleatorio-xyz789")
    text = client.get("/metrics").text
    for route in ("/lookup/:identifier", "/transactions/:id"):
        assert metric_value(text, "bank_http_requests_total", servico="accounts-api", rota=route) >= 1, route
    assert metric_value(text, "bank_http_requests_total", rota="/balance/me", status="401") >= 1
    assert metric_value(text, "bank_http_requests_total", rota="unmatched", status="404") >= 1
    assert "/caminho-aleatorio-xyz789" not in text


def test_metrica_de_duracao_usa_os_mesmos_buckets_do_node(client):
    text = client.get("/metrics").text
    for bucket in ("0.01", "0.05", "0.1", "0.3", "0.5", "1.0", "2.0", "5.0", "+Inf"):
        assert f'le="{bucket}"' in text, bucket


def test_metodo_errado_em_rota_existente_retorna_404_como_o_express(client):
    for method, path in (("GET", "/transfers"), ("POST", "/balance/me"), ("DELETE", "/me")):
        res = client.request(method, path, headers=auth(T2))
        assert (res.status_code, res.json()) == (404, {"error": "rota nao encontrada"}), (method, path)


def test_docs_nao_sao_expostos(client):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404, path


# ----------------------------------------------------------------------------- API Pix

def test_pix_keys_sao_autenticadas_e_isoladas_por_titular(client):
    assert client.get("/pix/keys").status_code == 401
    listed = client.get("/pix/keys", headers=auth(T1))
    assert listed.status_code == 200
    keys = listed.json()["items"]
    assert keys and all({"id", "type", "value", "createdAt"} <= set(key) for key in keys)
    other = client.get("/pix/keys", headers=auth(T2)).json()["items"][0]
    assert client.delete(f"/pix/keys/{other['id']}", headers=auth(T1)).status_code == 404


def test_pix_cpf_e_email_respeitam_a_origem_das_chaves(client):
    cpf = client.post("/pix/keys", headers=auth(T1), json={"keyType": "cpf"})
    assert cpf.status_code == 200  # o seed já tem a chave CPF do titular
    assert cpf.json()["type"] == "cpf"
    email = client.post("/pix/keys", headers=auth(T1), json={"keyType": "email"})
    assert email.status_code == 400  # a conta seed não tem e-mail Google verificado


def test_pix_chave_random_pode_ser_criada_e_excluida(client):
    created = client.post("/pix/keys", headers=auth(T1), json={"keyType": "random"})
    assert created.status_code == 201
    body = created.json()
    assert body["type"] == "random" and len(body["value"]) >= 24
    assert client.delete(f"/pix/keys/{body['id']}", headers=auth(T1)).status_code == 204
    assert client.delete(f"/pix/keys/{body['id']}", headers=auth(T1)).status_code == 404


def test_pix_transferencia_reutiliza_ledger_e_idempotencia(client):
    key = "pix-" + uuid.uuid4().hex
    headers = {**auth(T1), "Idempotency-Key": key}
    payload = {"pixKey": "000.000.005-05", "amountCents": 127}
    first = client.post("/pix/transfers", headers=headers, json=payload)
    second = client.post("/pix/transfers", headers=headers, json=payload)
    assert first.status_code == second.status_code == 201
    assert first.json()["transactionId"] == second.json()["transactionId"]
    changed = client.post("/pix/transfers", headers=headers, json={**payload, "amountCents": 128})
    assert changed.status_code == 409
    assert client.post("/pix/transfers", headers=auth(T1), json={"pixKey": "00003-3", "amountCents": 100}).status_code == 404
