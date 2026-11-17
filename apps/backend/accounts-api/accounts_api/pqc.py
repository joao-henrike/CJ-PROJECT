"""Versioned server attestations of authorized ledger receipts (not user signatures)."""
import argparse
import base64
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey, MLDSA65PublicKey
from cryptography.hazmat.primitives.asymmetric.mlkem import MLKEM768PrivateKey

ALGORITHM = "ML-DSA-65"
SCHEMA = "cjbank.receipt-attestation.v1"
CONTEXT = b"CJBank receipt attestation v1"
MAX_PAYLOAD = 32768


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _decode(value: str, limit: int) -> bytes:
    if not isinstance(value, str) or len(value) > ((limit + 2) // 3) * 4:
        raise ValueError("invalid base64 length")
    raw = base64.b64decode(value, validate=True)
    if len(raw) > limit:
        raise ValueError("invalid decoded length")
    return raw


def _key_id(public: bytes) -> str:
    return hashlib.sha256(public).hexdigest()


class ReceiptSigner:
    """One stable installation key; never generated in application workers."""

    def __init__(self, seed_hex: str):
        if not re.fullmatch(r"[0-9a-fA-F]{64}", seed_hex) or len(set(seed_hex.lower())) == 1:
            raise ValueError("invalid PQC receipt seed; expected generated 32-byte secret")
        self._private = MLDSA65PrivateKey.from_seed_bytes(bytes.fromhex(seed_hex))
        self._public = self._private.public_key().public_bytes_raw()
        self.key_id = _key_id(self._public)
        # Fail at startup when the configured backend cannot sign/verify.
        signature = self._private.sign(b"startup-check", CONTEXT)
        self._private.public_key().verify(signature, b"startup-check", CONTEXT)

    def public_record(self) -> dict:
        return {"algorithm": ALGORITHM, "keyId": self.key_id, "publicKey": _b64(self._public)}

    def attest(self, receipt: dict) -> dict:
        body = {
            "schema": SCHEMA,
            "algorithm": ALGORITHM,
            "keyId": self.key_id,
            "issuedAt": datetime.now(timezone.utc).isoformat(),
            "receipt": receipt,
        }
        raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                         allow_nan=False).encode("utf-8")
        if len(raw) > MAX_PAYLOAD:
            raise ValueError("receipt exceeds attestation limit")
        return {"algorithm": ALGORITHM, "keyId": self.key_id,
                "signedPayload": _b64(raw), "signature": _b64(self._private.sign(raw, CONTEXT))}


def configured_signer() -> ReceiptSigner | None:
    enabled = os.environ.get("PQC_RECEIPT_ENABLED", "false").lower()
    if enabled not in ("true", "false"):
        raise ValueError("PQC_RECEIPT_ENABLED must be true or false")
    if enabled == "false":
        return None
    return ReceiptSigner(os.environ.get("PQC_RECEIPT_SEED", ""))


def verify_attestation(envelope: dict, trusted_key: dict) -> dict:
    """Verify with a separately authenticated public key, not one supplied by envelope."""
    public = _decode(trusted_key["publicKey"], 1952)
    expected = _key_id(public)
    if (len(public) != 1952 or trusted_key.get("algorithm") != ALGORITHM
            or trusted_key.get("keyId") != expected or envelope.get("keyId") != expected
            or envelope.get("algorithm") != ALGORITHM):
        raise ValueError("wrong key or algorithm")
    raw = _decode(envelope["signedPayload"], MAX_PAYLOAD)
    signature = _decode(envelope["signature"], 3309)
    if len(signature) != 3309:
        raise ValueError("invalid signature length")
    MLDSA65PublicKey.from_public_bytes(public).verify(signature, raw, CONTEXT)
    body = json.loads(raw)
    if (not isinstance(body, dict) or body.get("schema") != SCHEMA
            or body.get("algorithm") != ALGORITHM or body.get("keyId") != expected
            or not isinstance(body.get("receipt"), dict)
            or not isinstance(body.get("issuedAt"), str)):
        raise ValueError("invalid signed schema")
    return body


def selftest() -> None:
    """Real library operations, using ephemeral keys; no production key material."""
    kem = MLKEM768PrivateKey.generate()
    secret, ciphertext = kem.public_key().encapsulate()
    if secret != kem.decapsulate(ciphertext):
        raise RuntimeError("ML-KEM-768 roundtrip failed")
    print("PASS: ML-KEM-768 encapsulate/decapsulate")
    from secrets import token_hex
    signer = ReceiptSigner(token_hex(32))
    receipt = {"id": 1, "amountCents": 100, "status": "success"}
    envelope = signer.attest(receipt)
    if verify_attestation(envelope, signer.public_record())["receipt"] != receipt:
        raise RuntimeError("receipt roundtrip failed")
    tampered = dict(envelope)
    body = json.loads(_decode(envelope["signedPayload"], MAX_PAYLOAD))
    body["receipt"]["amountCents"] += 1
    tampered["signedPayload"] = _b64(json.dumps(body).encode())
    try:
        verify_attestation(tampered, signer.public_record())
    except InvalidSignature:
        print("PASS: ML-DSA-65 signature and tamper rejection")
    else:
        raise RuntimeError("tampered receipt accepted")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("selftest")
    verify = sub.add_parser("verify")
    verify.add_argument("envelope", type=Path)
    verify.add_argument("trusted_key", type=Path)
    args = parser.parse_args()
    if args.command == "selftest":
        selftest()
        return
    try:
        attestation = json.loads(args.envelope.read_text(encoding="utf-8"))
        trusted = json.loads(args.trusted_key.read_text(encoding="utf-8"))
        verify_attestation(attestation, trusted)
    except (InvalidSignature, ValueError, KeyError, TypeError, OSError):
        raise SystemExit("FAIL: receipt attestation invalid or files unreadable") from None
    print("PASS: receipt signature valid against supplied trusted key")


if __name__ == "__main__":
    main()
