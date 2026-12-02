#!/usr/bin/env python3
"""Synthetic isolated CJ Bank E2E. Adapted from scripts/test-pix-pqc-live.py.
Runs inside the disposable accounts-api container, never the principal."""
import os, sys, json, secrets, io, contextlib, urllib.request, urllib.error, urllib.parse
if os.environ.get("CJBANK_DISPOSABLE_LAB") != "1" or os.environ.get("DB_HOST") != "db":
    raise SystemExit("FAIL: execution restricted to disposable lab")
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
    # SEED/PUBLIC/VERIFY are repository-owned constant Python snippets.
    # Input JSON is data only, never interpreted as code.
    old = sys.stdin
    out = io.StringIO()
    try:
        sys.stdin = io.StringIO(json.dumps(data))
        with contextlib.redirect_stdout(out):
            exec(code, {"__name__": "__main__"})
        return json.loads(out.getvalue())
    finally:
        sys.stdin = old

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
def request(method, path, expected=200, token=None, data=None, idem=None):
    assert path.startswith("/api/") and not any(c in path for c in "\r\n ")
    headers = {"Accept": "application/json"}
    if data is not None: headers["Content-Type"] = "application/json"
    if token: headers["Authorization"] = "Bearer " + token
    if idem: headers["Idempotency-Key"] = idem
    req = urllib.request.Request("http://gateway"+path, data=json.dumps(data).encode() if data is not None else None, headers=headers, method=method)
    try:
        with opener.open(req, timeout=15) as response:
            code, payload = response.status, response.read()
    except urllib.error.HTTPError as exc:
        code, payload = exc.code, b""
    if code != expected:
        raise RuntimeError(f"HTTP {method} {path.split('?')[0]}: {code}, esperado {expected}")
    if expected >= 400: return None
    return json.loads(payload)

def main():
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
    print("PASS: LOGIN + PIX + ML-DSA-65 no lab HTTP interno (TLS separado).")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL: "+type(exc).__name__+"; validacao local falhou", file=sys.stderr)
        sys.exit(1)
