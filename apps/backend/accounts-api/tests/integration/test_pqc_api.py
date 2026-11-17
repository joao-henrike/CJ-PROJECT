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
