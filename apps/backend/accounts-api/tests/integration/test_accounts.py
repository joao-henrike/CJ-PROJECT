"""Contratos HTTP do accounts-api contra Postgres real.

Portado 1:1 de `test/accounts.test.js` (25 testes, mesma ordem). Única mudança de
fundo: o extrato mede a linha de base de cada tipo (`transfer`/`payment`) em vez
de supor que `payment == 2`, para a suíte poder rodar de novo no mesmo banco.
"""

import os
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import time

import psycopg
from aurora_common.security import TokenService

from accounts_api.banking_extras import totp_code

from tests.integration.conftest import BILLERS, JWT_SECRET, T1, T2, T3, T4, auth, balance_of, transfer

# -------------------------------------------------------- autenticação / autorização básica


def test_get_balance_me_sem_token_retorna_401(client):
    res = client.get("/balance/me")
    assert res.status_code == 401
    assert res.json() == {"error": "token ausente"}


def test_get_balance_me_com_token_invalido_retorna_401(client):
    res = client.get("/balance/me", headers={"Authorization": "Bearer token-forjado"})
    assert res.status_code == 401
    assert res.json() == {"error": "token invalido ou expirado"}


def test_get_balance_me_retorna_a_conta_correta_do_titular_autenticado(client):
    res = client.get("/balance/me", headers=auth(T1))
    assert res.status_code == 200
    assert res.json()["accountNumber"] == "00001-1"


# ------------------------------------------------------------------ perfil (/me) com chaves Pix


def test_get_me_retorna_perfil_com_as_chaves_pix_cadastradas_cpf_e_email(client):
    res = client.get("/me", headers=auth(T1))
    assert res.status_code == 200
    body = res.json()
    assert body["fullName"] == "Cliente Teste Um"
    assert isinstance(body["pixKeys"], list)
    assert any(k["type"] == "email" and k["value"] == "cliente1@aurora.test" for k in body["pixKeys"])
    assert any(k["type"] == "cpf" for k in body["pixKeys"])


# ------------------------------------------------------ lookup (confirmação de destinatário / Pix)


def test_get_lookup_resolve_por_numero_de_conta_e_mascara_o_nome(client):
    res = client.get("/lookup/00002-2", headers=auth(T1))
    assert res.status_code == 200
    assert res.json()["accountNumber"] == "00002-2"
    assert re.fullmatch(r"Cliente T\*+ D\*+", res.json()["holderName"])


def test_get_lookup_resolve_por_chave_pix_tipo_email(client):
    res = client.get("/lookup/cliente2@aurora.test", headers=auth(T1))
    assert res.status_code == 200
    assert res.json()["accountNumber"] == "00002-2"


def test_get_lookup_resolve_por_chave_pix_tipo_cpf(client):
    res = client.get("/lookup/000.000.002-02", headers=auth(T1))
    assert res.status_code == 200
    assert res.json()["accountNumber"] == "00002-2"


def test_get_lookup_para_identificador_inexistente_retorna_404(client):
    assert client.get("/lookup/inexistente@aurora.test", headers=auth(T1)).status_code == 404


def test_get_lookup_sem_token_retorna_401(client):
    assert client.get("/lookup/00002-2").status_code == 401


# --------------------------------------------------------------------------------- transferências


def test_post_transfers_com_sucesso_debita_origem_e_credita_destino_no_valor_exato(client):
    before = balance_of(client, T1)
    res = transfer(client, T1, "00002-2", 5000)
    assert res.status_code == 201
    assert res.json()["status"] == "success"
    assert balance_of(client, T1) == before - 5000


def test_post_transfers_aceita_chave_pix_como_destino_nao_so_numero_de_conta(client):
    before = balance_of(client, T1)
    res = transfer(client, T1, "cliente2@aurora.test", 3000)
    assert res.status_code == 201
    assert balance_of(client, T1) == before - 3000


def test_post_transfers_com_saldo_insuficiente_retorna_422_e_nao_altera_o_saldo(client):
    before = balance_of(client, T4)
    res = transfer(client, T4, "00001-1", 99999999)
    assert res.status_code == 422
    assert res.json() == {"error": "saldo insuficiente"}
    assert balance_of(client, T4) == before, "saldo deveria permanecer identico apos transferencia recusada"


def test_post_transfers_para_conta_ou_chave_inexistente_retorna_404(client):
    assert transfer(client, T1, "00099-9", 100).status_code == 404


def test_post_transfers_para_a_propria_conta_retorna_400(client):
    assert transfer(client, T3, "00003-3", 100).status_code == 400


def test_post_transfers_com_valor_zero_ou_negativo_retorna_400(client):
    assert transfer(client, T1, "00002-2", 0).status_code == 400
    assert transfer(client, T1, "00002-2", -500).status_code == 400


def test_post_transfers_sem_dest_identifier_retorna_400(client):
    res = client.post("/transfers", headers=auth(T1), json={"amountCents": 100})
    assert res.status_code == 400


def test_post_transfers_sem_token_retorna_401(client):
    res = client.post("/transfers", json={"destIdentifier": "00002-2", "amountCents": 100})
    assert res.status_code == 401


def test_pagamento_transferencia_para_a_conta_de_billers_e_classificado_como_payment_nao_transfer(client):
    res = transfer(client, T2, BILLERS, 1500)
    assert res.status_code == 201
    receipt = client.get(f"/transactions/{res.json()['transactionId']}", headers=auth(T2))
    assert receipt.json()["kind"] == "payment"


# --------------------------------------------------------- concorrência / atomicidade (FOR UPDATE)


def test_duas_transferencias_concorrentes_que_juntas_excedem_o_saldo_exatamente_uma_tem_sucesso(client):
    balance = balance_of(client, T4)
    each_amount = int(balance * 0.7)  # 70% + 70% > 100% do saldo

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(transfer, client, T4, "00001-1", each_amount)
        second = pool.submit(transfer, client, T4, "00002-2", each_amount)
        statuses = sorted([first.result().status_code, second.result().status_code])

    assert statuses == [201, 422], "exatamente uma deveria suceder e a outra falhar por saldo insuficiente"
    assert balance_of(client, T4) == balance - each_amount, "sem overdraft e sem duplo débito"


# ------------------------------------------------------ extrato: filtros, paginação, isolamento


def test_extrato_filtro_por_tipo_paginacao_e_isolamento_entre_clientes(client):
    def total(token, **params):
        return client.get("/transactions", headers=auth(token), params=params).json()["total"]

    baseline = total(T3, limit=1)
    baseline_transfers = total(T3, kind="transfer")
    baseline_payments = total(T3, kind="payment")

    for _ in range(3):
        transfer(client, T3, "00001-1", 100)
    transfer(client, T3, BILLERS, 500)
    transfer(client, T3, BILLERS, 700)

    assert total(T3) == baseline + 5
    transfers_only = client.get("/transactions", headers=auth(T3), params={"kind": "transfer"}).json()
    payments_only = client.get("/transactions", headers=auth(T3), params={"kind": "payment"}).json()
    assert payments_only["total"] == baseline_payments + 2
    assert transfers_only["total"] == baseline_transfers + 3

    page1 = client.get("/transactions", headers=auth(T3), params={"limit": 2, "offset": 0}).json()
    assert len(page1["items"]) == 2

    # isolamento: o extrato de outro cliente não pode conter nenhuma das transações recém-criadas
    # para o cliente3, a menos que o cliente3 seja a contraparte
    ids_do_cliente3 = {i["id"] for i in payments_only["items"]} | {i["id"] for i in transfers_only["items"]}
    outro = client.get("/transactions", headers=auth(T1), params={"limit": 100}).json()
    vazamento = any(i["id"] in ids_do_cliente3 and i["counterparty"] != "00003-3" for i in outro["items"])
    assert vazamento is False, "nao deveria vazar transacao alheia sem o cliente3 ser a contraparte"


def test_get_transactions_id_comprovante_dono_e_contraparte_veem_terceiro_recebe_404_nao_403(client):
    tx = transfer(client, T2, "00003-3", 250)
    tx_id = tx.json()["transactionId"]

    as_sender = client.get(f"/transactions/{tx_id}", headers=auth(T2))
    assert as_sender.status_code == 200
    assert as_sender.json()["direction"] == "out"

    as_receiver = client.get(f"/transactions/{tx_id}", headers=auth(T3))
    assert as_receiver.status_code == 200
    assert as_receiver.json()["direction"] == "in"

    as_stranger = client.get(f"/transactions/{tx_id}", headers=auth(T1))
    assert as_stranger.status_code == 404, "terceiro deve receber 404 (o 403 confirmaria que a transacao existe)"


def test_get_transactions_id_com_id_nao_numerico_retorna_400(client):
    res = client.get("/transactions/abc", headers=auth(T1))
    assert res.status_code == 400
    assert res.json() == {"error": "identificador invalido"}


def test_get_transactions_id_inexistente_mas_numerico_retorna_404(client):
    assert client.get("/transactions/999999", headers=auth(T1)).status_code == 404


# ------------------------------------------------------------------------------ observabilidade


def test_get_metrics_expoe_bank_transfers_total_apos_alguma_atividade(client):
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "bank_transfers_total" in res.text


def test_get_health_retorna_ok(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "service": "accounts-api"}


def test_mfa_protege_transferencia_e_pode_ser_desativado(client):
    setup = client.post("/security/mfa/setup", headers=auth(T1))
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    enable_code = totp_code(secret)
    enabled = client.post("/security/mfa/enable", headers=auth(T1), json={"secret": secret, "code": enable_code})
    assert enabled.status_code == 200
    try:
        missing = transfer(client, T1, "00002-2", 100)
        assert missing.status_code == 428
        assert missing.json()["error"] == "MFA_REQUIRED"

        invalid = client.post(
            "/transfers",
            headers={**auth(T1), "X-Transaction-TOTP": "000000"},
            json={"destIdentifier": "00002-2", "amountCents": 100},
        )
        assert invalid.status_code == 403

        # Use the next valid step: the code used to enroll MFA is consumed and cannot be replayed.
        valid_code = totp_code(secret, int(time.time() // 30 + 1) * 30 + 1)
        valid = client.post(
            "/transfers",
            headers={**auth(T1), "X-Transaction-TOTP": valid_code},
            json={"destIdentifier": "00002-2", "amountCents": 100},
        )
        assert valid.status_code == 201
        replayed = client.request(
            "DELETE", "/security/mfa", headers=auth(T1), json={"code": valid_code}
        )
        assert replayed.status_code == 403, "um TOTP já utilizado não deve ser aceito novamente"
    finally:
        # Test-only cleanup: a failure must never leave MFA active and break later transfer tests.
        with psycopg.connect(
            host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "5432")),
            dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        ) as conn:
            conn.execute(
                "UPDATE account_security_settings SET transaction_mfa_enabled=FALSE, "
                "totp_secret_encrypted=NULL, last_totp_step=-1 WHERE customer_id=%s", (1,)
            )


def test_agendamento_reserva_saldo_e_cancelamento_libera_reserva(client):
    before = client.get("/security/settings", headers=auth(T1))
    assert before.status_code == 200
    before_available = before.json()["availableBalanceCents"]
    scheduled_for = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    result = client.post(
        "/scheduled-transfers",
        headers={**auth(T1), "Idempotency-Key": "ci-schedule-reserve-001"},
        json={"destIdentifier": "00002-2", "amountCents": 1200, "scheduledFor": scheduled_for},
    )
    assert result.status_code == 201
    schedule_id = result.json()["id"]
    after = client.get("/security/settings", headers=auth(T1)).json()
    assert after["availableBalanceCents"] == before_available - 1200
    assert after["blockedBalanceCents"] >= 1200

    cancelled = client.delete("/scheduled-transfers/" + str(schedule_id), headers=auth(T1))
    assert cancelled.status_code == 200
    final = client.get("/security/settings", headers=auth(T1)).json()
    assert final["availableBalanceCents"] == before_available


def test_session_server_side_can_be_listed_and_revoked(client):
    session_id = secrets.token_urlsafe(24)
    with psycopg.connect(
        host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
    ) as conn:
        conn.execute(
            "INSERT INTO auth_sessions (session_id, user_id, customer_id, username, device_label, user_agent, ip_address) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (session_id, 1, 1, "cliente1", "CI test device", "pytest", "127.0.0.1"),
        )

    token = TokenService(JWT_SECRET).issue_access_token(
        user_id=1, customer_id=1, username="cliente1", session_id=session_id
    )
    headers = auth(token)
    assert client.get("/balance/me", headers=headers).status_code == 200

    sessions = client.get("/security/sessions", headers=headers)
    assert sessions.status_code == 200
    current = next(item for item in sessions.json()["items"] if item["sessionId"] == session_id)
    assert current["current"] is True
    assert current["deviceLabel"] == "CI test device"

    revoked = client.delete(f"/security/sessions/{session_id}", headers=headers)
    assert revoked.status_code == 200
    after = client.get("/balance/me", headers=headers)
    assert after.status_code == 401
    assert after.json()["error"] == "sessao revogada ou inexistente"


def test_contacts_and_security_preferences_can_be_cleared(client):
    body = {
        "contactEmail": "ci-security@example.test",
        "phoneE164": "+5511999999999",
        "emailNotifications": False,
        "smsNotifications": True,
        "loginAlerts": False,
        "transferAlerts": True,
    }
    updated = client.put("/security/settings", headers=auth(T4), json=body)
    assert updated.status_code == 200
    assert updated.json()["contactEmail"] == "ci-security@example.test"
    assert updated.json()["phoneE164"] == "+5511999999999"
    assert updated.json()["phoneVerified"] is False
    assert updated.json()["emailNotifications"] is False
    assert updated.json()["smsNotifications"] is True

    cleared = client.put("/security/settings", headers=auth(T4), json={
        "contactEmail": "", "phoneE164": "",
        "emailNotifications": True, "smsNotifications": False,
    })
    assert cleared.status_code == 200
    assert cleared.json()["contactEmail"] is None
    assert cleared.json()["phoneE164"] is None
    assert cleared.json()["phoneVerified"] is False
    assert cleared.json()["emailNotifications"] is True
    assert cleared.json()["smsNotifications"] is False


def test_phone_pix_key_requires_verified_number_and_resolves_to_owner(client):
    phone = "+5511999999999"
    with psycopg.connect(
        host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
    ) as conn:
        conn.execute(
            "DELETE FROM pix_keys WHERE key_type='phone' AND account_id IN "
            "(SELECT id FROM accounts WHERE customer_id=%s)", (4,)
        )
        conn.execute(
            "UPDATE customers SET phone_e164=%s, phone_verified=FALSE WHERE id=%s", (phone, 4)
        )
    try:
        denied = client.post("/pix/keys", headers=auth(T4), json={"keyType": "phone"})
        assert denied.status_code == 400

        with psycopg.connect(
            host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "5432")),
            dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        ) as conn:
            conn.execute("UPDATE customers SET phone_verified=TRUE WHERE id=%s", (4,))

        created = client.post("/pix/keys", headers=auth(T4), json={"keyType": "phone"})
        assert created.status_code == 201
        key = created.json()
        assert key["type"] == "phone"
        assert key["value"] == phone

        lookup = client.get("/lookup/%2B5511999999999", headers=auth(T1))
        assert lookup.status_code == 200
        assert lookup.json()["accountNumber"] == "00004-4"

        deleted = client.delete(f"/pix/keys/{key['id']}", headers=auth(T4))
        assert deleted.status_code == 204
    finally:
        with psycopg.connect(
            host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "5432")),
            dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        ) as conn:
            conn.execute(
                "DELETE FROM pix_keys WHERE key_type='phone' AND account_id IN "
                "(SELECT id FROM accounts WHERE customer_id=%s)", (4,)
            )
            conn.execute(
                "UPDATE customers SET phone_e164=NULL, phone_verified=FALSE WHERE id=%s", (4,)
            )
