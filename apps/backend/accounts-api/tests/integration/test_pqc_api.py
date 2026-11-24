"""PQC API contracts against the same isolated MariaDB fixture as the other tests."""
from accounts_api.pqc import ReceiptSigner, verify_attestation
from tests.integration.conftest import T1, T2, T3, auth, balance_of, transfer


def test_signed_receipt_authorization_and_no_extra_debit(client):
    signer = ReceiptSigner("ab" * 32)
    original_signer = client.app.state.receipt_signer
    client.app.state.receipt_signer = signer
    try:
        original_balance = balance_of(client, T1)
        result = transfer(client, T1, "00002-2", 25)
        assert result.status_code == 201
        tx = result.json()["transactionId"]
        url = f"/transactions/{tx}/signed-receipt"
        assert client.get(url).status_code == 401
        assert client.get("/pqc/receipt-key").status_code == 401
        assert client.get(url, headers=auth(T3)).status_code == 404
        key = client.get("/pqc/receipt-key", headers=auth(T1))
        assert key.status_code == 200
        assert key.json() == signer.public_record()
        for token, direction in ((T1, "out"), (T2, "in")):
            res = client.get(url, headers=auth(token))
            assert res.status_code == 200
            assert res.headers["cache-control"] == "no-store"
            attestation = verify_attestation(res.json(), key.json())
            ordinary = client.get(f"/transactions/{tx}", headers=auth(token))
            assert ordinary.status_code == 200
            assert attestation["receipt"] == ordinary.json()
            assert attestation["receipt"]["amountCents"] == 25
            assert attestation["receipt"]["direction"] == direction
        assert balance_of(client, T1) == original_balance - 25
        assert 'cjbank_pqc_receipts_total{result="signed"}' in client.get("/metrics").text
        client.app.state.receipt_signer = None
        assert client.get(url, headers=auth(T1)).status_code == 503
        assert client.get("/pqc/receipt-key", headers=auth(T1)).status_code == 503
        assert client.get(url, headers=auth(T3)).status_code == 404
        assert client.get(f"/transactions/{tx}", headers=auth(T1)).status_code == 200
    finally:
        client.app.state.receipt_signer = original_signer


def test_pix_duas_contas_pqc(monkeypatch):
    """Real MariaDB + real Pix routes + configured ML-DSA; isolated Compose only."""
    import asyncio
    import base64
    import json
    import os
    import secrets

    import asyncmy
    import pytest
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.mlkem import MLKEM768PrivateKey
    from fastapi.testclient import TestClient
    from accounts_api.main import create_app
    from accounts_api.settings import AccountsSettings
    from tests.integration.conftest import token_for

    if (os.getenv("DB_HOST"), os.getenv("DB_NAME")) != ("test-db", "banco_aurora_test"):
        pytest.skip("Execute apenas no MariaDB descartavel do Compose de testes.")

    async def seed():
        connection = await asyncmy.connect(
            host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "3306")),
            user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
            db=os.environ["DB_NAME"], autocommit=False,
            charset="utf8mb4", connect_timeout=5,
        )
        accounts = []
        try:
            async with connection.cursor() as cursor:
                for label, cents in (("A", 100000), ("B", 50000)):
                    suffix = secrets.token_hex(6)
                    username = f"pqc_lab_{label}_{suffix}"
                    await cursor.execute("INSERT INTO customers (full_name) VALUES (%s)",
                                         (f"Conta ficticia PQC {label} {suffix}",))
                    customer = cursor.lastrowid
                    # These fixtures have no usable login password. Test JWTs are
                    # issued by the existing dedicated suite, not the live service.
                    await cursor.execute(
                        "INSERT INTO users (customer_id, username, password_hash, auth_provider) VALUES (%s,%s,%s,'local')",
                        (customer, username, "!test-fixture-no-login"),
                    )
                    number = f"PQC-{suffix}"
                    await cursor.execute(
                        "INSERT INTO accounts (customer_id, account_number, balance_cents) VALUES (%s,%s,%s)",
                        (customer, number, cents),
                    )
                    accounts.append((customer, username, number))
            await connection.commit()
            return accounts
        except BaseException:
            await connection.rollback()
            raise
        finally:
            connection.close()

    a, b = asyncio.run(seed())
    ta, tb = (token_for(customer, username) for customer, username, _ in (a, b))
    monkeypatch.setenv("PQC_RECEIPT_ENABLED", "true")
    seed_hex = secrets.token_hex(32)
    monkeypatch.setenv("PQC_RECEIPT_SEED", seed_hex)
    # Derive the independently expected trusted public key from the test fixture.
    trusted_key = ReceiptSigner(seed_hex).public_record()
    with TestClient(create_app(AccountsSettings()), raise_server_exceptions=False) as api:
        def ok(response, status):
            assert response.status_code == status, f"{response.request.method} {response.request.url.path}: {response.status_code}"
            return response.json()

        for token, account in ((ta, a), (tb, b)):
            assert ok(api.get("/balance/me", headers=auth(token)), 200)["accountNumber"] == account[2]
        assert (balance_of(api, ta), balance_of(api, tb)) == (100000, 50000)
        print("PASS: duas contas ficticias novas: A=R$ 1.000,00; B=R$ 500,00")
        ka, kb = [
            ok(api.post("/pix/keys", headers=auth(token), json={"keyType": "random"}), 201)["value"]
            for token in (ta, tb)
        ]
        assert ka != kb
        assert ok(api.get("/pqc/receipt-key", headers=auth(ta)), 200) == trusted_key
        assert ok(api.get("/pqc/receipt-key", headers=auth(tb)), 200) == trusted_key
        ids = []
        for source, destination, key, cents, expected in (
            (ta, tb, kb, 12500, (87500, 62500)),
            (tb, ta, ka, 4000, (91500, 58500)),
        ):
            headers = {**auth(source), "Idempotency-Key": secrets.token_hex(16)}
            data = {"pixKey": key, "amountCents": cents}
            tx = ok(api.post("/pix/transfers", headers=headers, json=data), 201)
            txid = tx["transactionId"]
            ids.append(txid)
            assert tx["status"] == "success"
            assert (balance_of(api, ta), balance_of(api, tb)) == expected
            assert sum(expected) == 150000
            url = f"/transactions/{txid}/signed-receipt"
            assert api.get(url).status_code == 401
            assert api.get(url, headers=auth(T3)).status_code == 404
            for token, direction in ((source, "out"), (destination, "in")):
                resp = api.get(url, headers=auth(token))
                envelope = ok(resp, 200)
                assert resp.headers["cache-control"] == "no-store"
                body = verify_attestation(envelope, trusted_key)
                assert body["receipt"] == ok(api.get(f"/transactions/{txid}", headers=auth(token)), 200)
                assert body["receipt"]["amountCents"] == cents
                assert body["receipt"]["direction"] == direction
                altered = dict(envelope)
                payload = json.loads(base64.b64decode(envelope["signedPayload"]))
                payload["receipt"]["amountCents"] += 1
                altered["signedPayload"] = base64.b64encode(json.dumps(payload).encode()).decode()
                with pytest.raises(InvalidSignature):
                    verify_attestation(altered, trusted_key)
            assert (balance_of(api, ta), balance_of(api, tb)) == expected
            print(f"PASS: Pix {cents} centavos; comprovantes ML-DSA-65 validos; adulteracao rejeitada")
        assert ids[0] != ids[1]
        assert 'cjbank_pqc_receipt_enabled 1.0' in api.get("/metrics").text
        print("PASS: saldo final A=R$ 915,00; B=R$ 585,00; total R$ 1.500,00")
        print("PASS: comprovantes protegidos de terceiros; assinatura nao altera saldo")

    kem = MLKEM768PrivateKey.generate()
    shared, ciphertext = kem.public_key().encapsulate()
    assert kem.decapsulate(ciphertext) == shared
    print("PASS: ML-KEM-768 encapsulamento/decapsulamento (primitiva isolada)")


def test_http_metrics_initialization_does_not_record_requests():
    from aurora_common.metrics import HttpMetrics, create_registry

    registry = create_registry()
    metrics = HttpMetrics("accounts-api", registry)
    route = "/transactions/:id/signed-receipt"
    labels = {"servico": "accounts-api", "rota": route, "metodo": "GET", "status": "200"}
    metrics.initialize(route, "GET", 200)
    assert registry.get_sample_value("bank_http_requests_total", labels) == 0
    assert registry.get_sample_value("bank_http_request_duration_seconds_count", labels) == 0
    assert registry.get_sample_value("bank_http_request_duration_seconds_sum", labels) == 0
    metrics.observe(route, "GET", 200, 0.02)
    metrics.initialize(route, "GET", 200)
    assert registry.get_sample_value("bank_http_requests_total", labels) == 1
    assert registry.get_sample_value("bank_http_request_duration_seconds_count", labels) == 1
    assert registry.get_sample_value("bank_http_request_duration_seconds_sum", labels) == 0.02
