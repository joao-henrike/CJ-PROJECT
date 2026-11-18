#!/usr/bin/env python3
"""Authorized local academic lab only: real login + Pix + signed receipts over hybrid TLS."""
import argparse
import base64
import http.client
import io
import json
import pathlib
import secrets
import subprocess
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
CA = ROOT / "infra/.local-ca/ca.crt"
HOST = "cjbank.com"
DC = ["sudo", "docker", "compose", "--env-file", "infra/.env", "--profile", "https",
      "-f", "infra/docker-compose.yml", "-f", "infra/docker-compose.https.yml",
      "-f", "infra/docker-compose.security.yml", "-f", "infra/docker-compose.pqc.yml"]
SEED = r"""
import asyncio, json, os, sys, bcrypt, asyncmy
async def main():
    rows = json.load(sys.stdin)
    assert os.environ["DB_HOST"] == "db"
    conn = await asyncmy.connect(host="db", port=int(os.getenv("DB_PORT","3306")),
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        db=os.environ["DB_NAME"], autocommit=False, charset="utf8mb4", connect_timeout=5)
    result = []
    try:
        async with conn.cursor() as cur:
            for row in rows:
                assert row["username"].startswith("pqc_lab_")
                await cur.execute("INSERT INTO customers(full_name) VALUES (%s)",(row["name"],))
                customer = cur.lastrowid
                hashed = bcrypt.hashpw(row["password"].encode(),bcrypt.gensalt(10)).decode()
                await cur.execute("INSERT INTO users(customer_id,username,password_hash,auth_provider) VALUES (%s,%s,%s,'local')",(customer,row["username"],hashed))
                await cur.execute("INSERT INTO accounts(customer_id,account_number,balance_cents) VALUES (%s,%s,%s)",(customer,row["number"],row["balance"]))
                result.append(customer)
        await conn.commit()
        print(json.dumps(result))
    except BaseException:
        await conn.rollback()
        raise
    finally:
        conn.close()
asyncio.run(main())
"""
PUBLIC = """
import json
from accounts_api.pqc import configured_signer
signer=configured_signer()
if signer is None:
    raise SystemExit('PQC disabled')
print(json.dumps(signer.public_record()))
"""
VERIFY = r"""
import base64, json, sys
from cryptography.exceptions import InvalidSignature
from accounts_api.pqc import verify_attestation
data=json.load(sys.stdin)
for record in data["records"]:
    e=record["envelope"]
    body=verify_attestation(e,data["key"])
    assert body["receipt"]==record["ordinary"]
    assert body["receipt"]["id"]==record["id"]
    assert body["receipt"]["amountCents"]==record["cents"]
    assert body["receipt"]["direction"]==record["direction"]
    altered=dict(e)
    payload=json.loads(base64.b64decode(e["signedPayload"]))
    payload["receipt"]["amountCents"]+=1
    altered["signedPayload"]=base64.b64encode(json.dumps(payload).encode()).decode()
    try:
        verify_attestation(altered,data["key"])
    except InvalidSignature:
        pass
    else:
        raise RuntimeError("tampering accepted")
print(json.dumps({"verified":len(data["records"])}))
"""

def container_json(service, code, data=None):
    result = subprocess.run(DC + ["exec", "-T", service, "python", "-c", code],
                            input=json.dumps(data).encode() if data is not None else b"",
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT, timeout=60)
    if result.returncode:
        raise RuntimeError(f"Falha na operacao local autorizada do {service}; verifique seus logs.")
    return json.loads(result.stdout)

class MemorySocket:
    def __init__(self, raw):
        self.raw = raw
    def makefile(self, *_args, **_kwargs):
        return io.BytesIO(self.raw)

def request(method, path, expected=200, token=None, data=None, idem=None):
    if not path.startswith("/") or any(c in path for c in "\r\n "):
        raise RuntimeError("Caminho HTTP invalido")
    payload = json.dumps(data, separators=(",", ":")).encode() if data is not None else b""
    headers = [f"{method} {path} HTTP/1.1", f"Host: {HOST}", "Connection: close",
               "User-Agent: CJBank-PQC-Lab", "Accept: application/json",
               f"Content-Length: {len(payload)}"]
    if data is not None:
        headers.append("Content-Type: application/json")
    if token:
        headers.append("Authorization: Bearer " + token)
    if idem:
        headers.append("Idempotency-Key: " + idem)
    raw = ("\r\n".join(headers) + "\r\n\r\n").encode() + payload
    proc = subprocess.run(["openssl", "s_client", "-connect", "127.0.0.1:443",
                           "-servername", HOST, "-CAfile", str(CA),
                           "-verify_hostname", HOST, "-verify_return_error",
                           "-tls1_3", "-groups", "X25519MLKEM768", "-quiet"],
                          input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25)
    if proc.returncode:
        raise RuntimeError(f"FAIL: TLS hibrido/CA/hostname em {method} {path.split('?')[0]}")
    response = http.client.HTTPResponse(MemorySocket(proc.stdout), method=method)
    response.begin()
    body = response.read()
    if response.status != expected:
        raise RuntimeError(f"FAIL: {method} {path} HTTP {response.status}; esperado {expected}")
    if expected == 200 and path == "/tls-health":
        assert body.strip() == b"tls-ok"
        return None
    if expected >= 400:
        return None
    return json.loads(body)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="create two new synthetic accounts in the local lab ledger")
    args = parser.parse_args()
    if not args.apply:
        parser.error("Use --apply somente na instalacao academica local, com dados ficticios.")
    if not CA.is_file() or not (ROOT / "infra/.env").is_file():
        raise RuntimeError("CA ou ambiente local ausente")
    subprocess.run(["sudo", "-v"], check=True)
    # Do not resolve the public DNS or allow alternate network targets.
    request("GET", "/tls-health")
    print("PASS: TLS 1.3 hibrido exclusivo + CA/hostname + loopback", flush=True)
    trusted = container_json("accounts-api", PUBLIC)
    assert trusted["algorithm"] == "ML-DSA-65"
    rows = []
    for label, balance in (("A", 100000), ("B", 50000)):
        suffix = secrets.token_hex(6)
        rows.append({"name": f"LAB PQC {label} {suffix}", "username": f"pqc_lab_{label.lower()}_{suffix}",
                     "password": secrets.token_urlsafe(32), "number": f"PQC-{suffix}", "balance": balance})
    ids = container_json("auth-service", SEED, rows)
    assert len(ids) == 2 and ids[0] != ids[1]
    print("PASS: duas contas ficticias novas no MariaDB local; registros de teste preservados.", flush=True)
    for row in rows:
        print("Conta de teste:", row["username"], row["number"], flush=True)
    tokens = []
    records = []
    def balances():
        return tuple(request("GET", "/api/accounts/balance/me", token=t)["balanceCents"] for t in tokens)
    try:
        for row, customer in zip(rows, ids):
            login = request("POST", "/api/auth/login", data={"username":row["username"], "password":row["password"]})
            tokens.append(login["token"])
            assert login["customer"]["id"] == customer
            assert request("GET", "/api/accounts/balance/me", token=tokens[-1])["accountNumber"] == row["number"]
        assert balances() == (100000, 50000)
        print("PASS: dois logins reais, sessoes e saldos iniciais", flush=True)
        keys = [request("POST", "/api/pix/keys", 201, token=t, data={"keyType":"random"})["value"] for t in tokens]
        assert keys[0] != keys[1]
        for token in tokens:
            assert request("GET", "/api/accounts/pqc/receipt-key", token=token) == trusted
        txids = []
        for src, dst, cents, expected in ((0,1,12500,(87500,62500)), (1,0,4000,(91500,58500))):
            idem = secrets.token_hex(16)
            tx = request("POST", "/api/pix/transfers", 201, token=tokens[src],
                         data={"pixKey":keys[dst],"amountCents":cents}, idem=idem)
            assert tx["status"] == "success" and tx["amountCents"] == cents
            assert balances() == expected
            txid = tx["transactionId"]
            txids.append(txid)
            url = f"/api/accounts/transactions/{txid}"
            request("GET", url+"/signed-receipt", 401)
            for user, direction in ((src,"out"),(dst,"in")):
                records.append({
                    "envelope":request("GET",url+"/signed-receipt",token=tokens[user]),
                    "ordinary":request("GET",url,token=tokens[user]),
                    "id":txid,"cents":cents,"direction":direction,
                })
            assert balances() == expected
            print(f"PASS: Pix {cents} centavos; transacao {txid}; saldos {expected}", flush=True)
        assert txids[0] != txids[1]
        assert container_json("accounts-api", VERIFY, {"key":trusted,"records":records}) == {"verified":4}
        assert balances() == (91500,58500)
        print("PASS: quatro atestacoes ML-DSA-65 verificadas; quatro adulteracoes rejeitadas", flush=True)
        print("PASS: A=R$ 915,00; B=R$ 585,00; total R$ 1.500,00", flush=True)
    finally:
        failed = False
        for token in tokens:
            try:
                sessions=request("GET","/api/accounts/security/sessions",token=token)["items"]
                current=[s for s in sessions if s["current"] and not s["revoked"]]
                if len(current)!=1:
                    raise RuntimeError("sessao atual nao identificada")
                sid=urllib.parse.quote(current[0]["sessionId"],safe="")
                request("DELETE","/api/accounts/security/sessions/"+sid,token=token)
                request("GET","/api/accounts/balance/me",401,token=token)
            except Exception:
                failed=True
                print("WARN: revogacao de sessao de teste nao confirmada; token nao exibido.",file=sys.stderr)
        if failed:
            raise RuntimeError("Revogacao de sessao pendente")
    print("PASS: sessoes de teste revogadas; ledger ficticio preservado.")
    print("PASS: LOGIN + PIX + ML-DSA-65 SOBRE TLS HIBRIDO NA INSTALACAO LOCAL.")

if __name__ == "__main__":
    try:
        main()
    except (AssertionError, RuntimeError, ValueError, KeyError, OSError, subprocess.SubprocessError, http.client.HTTPException) as exc:
        # Avoid dumping request payloads, tokens, database environment or key seed.
        print(f"FAIL: {type(exc).__name__}: {exc if isinstance(exc, RuntimeError) else 'validacao/interacao local falhou'}",file=sys.stderr)
        sys.exit(1)
