#!/usr/bin/env python3
"""Synthetic isolated CJ Bank E2E. Adapted from scripts/test-pix-pqc-live.py.
Runs inside the disposable accounts-api container, never the principal."""
import os, sys, json, secrets, io, contextlib, urllib.request, urllib.error, urllib.parse
if os.environ.get("CJBANK_DISPOSABLE_LAB") != "1" or os.environ.get("DB_HOST") != "db":
    raise SystemExit("FAIL: execution restricted to disposable lab")
# The orchestrator supplies ephemeral credentials from the isolated Auth image.
# Accounts API deliberately does not depend on bcrypt.
def credentials():
    if not isinstance(globals().get("FIXTURE_CREDENTIALS"), list) or not FIXTURE_CREDENTIALS:
        raise RuntimeError("missing fixture credential stream; use scripts/cjbank.sh")
    password, password_hash = FIXTURE_CREDENTIALS.pop()
    assert isinstance(password, str) and len(password) >= 32
    return {"password": password, "password_hash": password_hash}

SEED = r"""
import asyncio, json, os, sys, asyncmy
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
                hashed = row["password_hash"]
                assert isinstance(hashed, str) and len(hashed) == 60 and hashed.startswith(("$2a$", "$2b$", "$2y$"))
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
def request(method, path, expected=200, token=None, data=None, idem=None, totp=None):
    assert path.startswith("/api/") and not any(c in path for c in "\r\n ")
    headers = {"Accept": "application/json"}
    if data is not None: headers["Content-Type"] = "application/json"
    if token: headers["Authorization"] = "Bearer " + token
    if idem: headers["Idempotency-Key"] = idem
    if totp: headers["X-Transaction-TOTP"] = totp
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
                     **credentials(), "number": f"PQC-{suffix}", "balance": balance})
    ids = container_json("accounts-api", SEED, rows)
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



# Additional business scenarios; all identities are newly generated per run.
import asyncio, base64, hashlib, hmac, struct, time
from datetime import datetime, timedelta, timezone

A = "/api/accounts"
def otp(secret, step):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 15
    return f"{(int.from_bytes(digest[offset:offset+4], 'big') & 0x7fffffff) % 1000000:06d}"

def new_step(step):
    while int(time.time()) // 30 <= step or time.time() % 30 > 24:
        time.sleep(0.5)
    return int(time.time()) // 30

def enable(token):
    secret = request("POST", A+"/security/mfa/setup", token=token)["secret"]
    step = new_step(-1)
    assert request("POST", A+"/security/mfa/enable", token=token, data={"secret":secret,"code":otp(secret,step)})["enabled"]
    return secret, step

def fixtures(n):
    rows=[]
    for _ in range(n):
        suffix=secrets.token_hex(6)
        rows.append({"name":"Synthetic Lab "+suffix,"username":"pqc_lab_"+suffix,**credentials(),"number":"LAB-"+suffix,"balance":100000})
    ids=container_json("accounts-api",SEED,rows)
    assert len(ids)==n and len(set(ids))==n
    return rows,ids

def login_all(rows,tokens):
    for row in rows:
        tokens.append(request("POST","/api/auth/login",data={"username":row["username"],"password":row["password"]})["token"])
        time.sleep(0.25)

def revoke(tokens):
    for token in tokens:
        sessions=request("GET",A+"/security/sessions",token=token)["items"]
        current=[s for s in sessions if s["current"] and not s["revoked"]]
        assert len(current)==1
        request("DELETE",A+"/security/sessions/"+urllib.parse.quote(current[0]["sessionId"],safe=""),token=token)
        request("GET",A+"/balance/me",401,token=token)

def balances(tokens):
    return tuple(request("GET",A+"/balance/me",token=t)["balanceCents"] for t in tokens)

def mfa_scenario():
    rows,_=fixtures(2); tokens=[]
    try:
        login_all(rows,tokens)
        secret,step=enable(tokens[0])
        data={"destIdentifier":rows[1]["number"],"amountCents":1000}
        path=A+"/transfers"
        request("POST",path,428,token=tokens[0],data=data,idem=secrets.token_hex(16))
        step=new_step(step)
        wrong=next(f"{i:06d}" for i in range(10) if f"{i:06d}" not in {otp(secret,k) for k in range(step-1,step+2)})
        request("POST",path,403,token=tokens[0],data=data,idem=secrets.token_hex(16),totp=wrong)
        assert balances(tokens)==(100000,100000)
        code=otp(secret,step)
        request("POST",path,201,token=tokens[0],data=data,idem=secrets.token_hex(16),totp=code)
        request("POST",path,403,token=tokens[0],data=data,idem=secrets.token_hex(16),totp=code)
        assert balances(tokens)==(99000,101000)
        print("PASS: MFA obrigatorio, invalido, valido, replay e conservacao de saldo")
    finally:
        revoke(tokens)

def card_schedule_scenario():
    rows,_=fixtures(2); tokens=[]
    try:
        login_all(rows,tokens); a,b=tokens
        card=request("POST",A+"/cards",201,token=a,data={"type":"virtual"})
        cid=card["id"]
        assert not {"pan","cvv","cardNumber"} & set(card)
        assert any(c["id"]==cid for c in request("GET",A+"/cards",token=a)["items"])
        assert not any(c["id"]==cid for c in request("GET",A+"/cards",token=b)["items"])
        status=A+f"/cards/{cid}/status"
        request("POST",status,404,token=b,data={"status":"frozen"})
        request("POST",status,token=a,data={"status":"frozen"})
        payment={"cardId":cid,"destIdentifier":"BILLERS-0","billerName":"Synthetic Lab Shop","amountCents":500}
        request("POST",A+"/cards/payments",403,token=a,data=payment,idem=secrets.token_hex(16))
        request("POST",status,token=a,data={"status":"active"})
        key=secrets.token_hex(16)
        first=request("POST",A+"/cards/payments",201,token=a,data=payment,idem=key)
        again=request("POST",A+"/cards/payments",201,token=a,data=payment,idem=key)
        assert first["transactionId"]==again["transactionId"] and balances(tokens)==(99500,100000)
        print("PASS: cartao virtual, isolamento, bloqueio e pagamento idempotente")
        path=A+"/scheduled-transfers"
        future=lambda seconds:(datetime.now(timezone.utc)+timedelta(seconds=seconds)).isoformat()
        data={"destIdentifier":rows[1]["number"],"amountCents":20000,"scheduledFor":future(600)}
        key=secrets.token_hex(16)
        job=request("POST",path,201,token=a,data=data,idem=key)
        assert request("POST",path,200,token=a,data=data,idem=key)["id"]==job["id"]
        request("POST",path,409,token=a,data=dict(data,amountCents=20001),idem=key)
        request("POST",path,422,token=a,data=dict(data,amountCents=90000),idem=secrets.token_hex(16))
        assert request("GET",A+"/security/settings",token=a)["blockedBalanceCents"]==20000
        assert not request("GET",path,token=b)["items"]
        request("DELETE",path+"/"+str(job["id"]),404,token=b)
        request("DELETE",path+"/"+str(job["id"]),token=a)
        assert request("GET",A+"/security/settings",token=a)["blockedBalanceCents"]==0
        request("DELETE",path+"/"+str(job["id"]),404,token=a)
        job=request("POST",path,201,token=a,data=dict(data,amountCents=12500,scheduledFor=future(45)),idem=secrets.token_hex(16))
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            item=next(x for x in request("GET",path,token=a)["items"] if x["id"]==job["id"])
            if item["status"]=="executed": break
            if item["status"]!="scheduled": raise RuntimeError("worker falhou")
            time.sleep(5)
        else: raise RuntimeError("worker nao executou no prazo")
        assert balances(tokens)==(87000,112500)
        assert request("GET",A+"/security/settings",token=a)["blockedBalanceCents"]==0
        time.sleep(12)
        assert balances(tokens)==(87000,112500)
        print("PASS: reserva, conflito de idempotencia, cancelamento e execucao unica observada")
    finally:
        revoke(tokens)

async def roles(ids,enable_roles):
    import asyncmy
    conn=await asyncmy.connect(host="db",port=int(os.getenv("DB_PORT","3306")),user=os.environ["DB_USER"],password=os.environ["DB_PASSWORD"],db=os.environ["DB_NAME"],autocommit=False)
    try:
        async with conn.cursor() as cur:
            for customer,role in zip(ids,("manager","supervisor","supervisor")):
                if enable_roles:
                    await cur.execute("INSERT INTO staff_roles(user_id,role,enabled) SELECT id,%s,1 FROM users WHERE customer_id=%s AND username LIKE 'pqc_lab_%%'",(role,customer))
                    assert cur.rowcount==1
                else:
                    await cur.execute("UPDATE staff_roles SET enabled=0 WHERE user_id IN (SELECT id FROM users WHERE customer_id=%s AND username LIKE 'pqc_lab_%%')",(customer,))
        await conn.commit()
    finally: conn.close()

def admin_scenario():
    rows,ids=fixtures(4); tokens=[]
    admin=A+"/admin"
    try:
        asyncio.run(roles(ids[1:],True))
        login_all(rows,tokens); client,manager,s1,s2=tokens
        request("GET",admin+"/me",401)
        request("GET",admin+"/me",403,token=client)
        auth=[enable(t) for t in tokens[1:]]
        case={"accountNumber":rows[0]["number"],"caseRef":"LAB-"+secrets.token_hex(6).upper(),"reasonCode":"security_incident"}
        request("POST",admin+"/lookup",428,token=manager,data=case)
        step=new_step(max(s for _,s in auth))
        for t,(secret,_) in zip(tokens[1:],auth):
            assert request("POST",admin+"/step-up",token=t,data={"code":otp(secret,step)})["expiresInSeconds"]==600
        request("GET",admin+"/audit",403,token=manager)
        row=request("POST",admin+"/lookup",token=manager,data=case)
        assert row["holderMasked"]!=rows[0]["name"] and "balanceCents" not in row
        account=admin+"/accounts/"+str(row["id"])
        assert request("POST",account+"/freeze",token=manager,data=case)["status"]=="frozen"
        release=dict(case,caseRef="LAB-"+secrets.token_hex(6).upper(),reasonCode="review_completed")
        request("POST",admin+"/lookup",token=s1,data=release)
        req=request("POST",account+"/unfreeze-requests",201,token=s1,data=release)
        decision=admin+"/unfreeze-requests/"+str(req["caseId"])+"/decision"
        approve={"decision":"approve","decisionReason":"verified"}
        request("POST",decision,403,token=manager,data=approve)
        request("POST",decision,403,token=s1,data=approve)
        assert request("POST",decision,token=s2,data=approve)["status"]=="approved"
        request("POST",decision,409,token=s2,data=approve)
        assert request("POST",admin+"/lookup",token=manager,data=case)["status"]=="active"
        assert any(x["action"]=="release_approved" and x["targetAccountId"]==row["id"] for x in request("GET",admin+"/audit",token=s2)["items"])
        assert balances(tokens)==(100000,)*4
        for t in tokens[1:]: request("DELETE",admin+"/step-up",token=t)
        print("PASS: RBAC, step-up, mascaramento, segregacao de aprovacao e auditoria")
    finally:
        try: revoke(tokens)
        finally: asyncio.run(roles(ids[1:],False))


def workload_scenario():
    rows,_=fixtures(1); tokens=[]
    try:
        login_all(rows,tokens)
        for i in range(35):
            assert request("GET",A+"/balance/me",token=tokens[0])["balanceCents"]==100000
            time.sleep(1)
        print("PASS: 35 consultas autenticadas de saldo no lab")
    finally:
        revoke(tokens)

if __name__ == "__main__":
    try:
        mode=sys.argv[1] if len(sys.argv)>1 else "pqc"
        {"pqc":main,"mfa":mfa_scenario,"cards":card_schedule_scenario,"admin":admin_scenario,"workload":workload_scenario}[mode]()
    except ModuleNotFoundError as exc:
        import re
        name=exc.name or ""
        safe=name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*",name) else "desconhecido"
        print("FAIL: modulo Python ausente: "+safe, file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print("FAIL: "+type(exc).__name__+"; validacao local falhou", file=sys.stderr)
        sys.exit(1)
