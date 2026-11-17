import base64
import json

import pytest
from cryptography.exceptions import InvalidSignature

from accounts_api.pqc import ReceiptSigner, configured_signer, selftest, verify_attestation


def test_receipt_roundtrip_replica_and_tamper():
    first = ReceiptSigner("12" * 32)
    second = ReceiptSigner("12" * 32)
    other = ReceiptSigner("34" * 32)
    assert first.public_record() == second.public_record()
    receipt = {"id": 1, "amountCents": 100, "from": {"accountNumber": "LAB-01"}}
    envelope = first.attest(receipt)
    assert verify_attestation(envelope, second.public_record())["receipt"] == receipt
    with pytest.raises(ValueError):
        verify_attestation(envelope, other.public_record())
    body = json.loads(base64.b64decode(envelope["signedPayload"]))
    body["receipt"]["amountCents"] = 101
    envelope["signedPayload"] = base64.b64encode(json.dumps(body).encode()).decode()
    with pytest.raises(InvalidSignature):
        verify_attestation(envelope, second.public_record())


def test_signature_tamper():
    signer = ReceiptSigner("ab" * 32)
    envelope = signer.attest({"id": 1})
    sig = bytearray(base64.b64decode(envelope["signature"]))
    sig[0] ^= 1
    envelope["signature"] = base64.b64encode(sig).decode()
    with pytest.raises(InvalidSignature):
        verify_attestation(envelope, signer.public_record())


def test_invalid_configuration(monkeypatch):
    monkeypatch.setenv("PQC_RECEIPT_ENABLED", "false")
    monkeypatch.delenv("PQC_RECEIPT_SEED", raising=False)
    assert configured_signer() is None
    monkeypatch.setenv("PQC_RECEIPT_ENABLED", "true")
    with pytest.raises(ValueError):
        configured_signer()
    monkeypatch.setenv("PQC_RECEIPT_SEED", "ab" * 32)
    assert configured_signer() is not None


def test_real_primitives():
    selftest()
