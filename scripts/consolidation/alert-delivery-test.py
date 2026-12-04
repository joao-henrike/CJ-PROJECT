"""Explicit local diagnostic: Alertmanager -> MITRE persistence, firing and resolved."""
import datetime
import json
import os
from pathlib import Path
import secrets
import sys
import time
import urllib.request
import yaml

BASE="http://alertmanager:9093"
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def req(path,payload=None):
    r=urllib.request.Request(BASE+path,data=None if payload is None else json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
    with OPENER.open(r,timeout=5) as response:
        if response.status not in (200,202):
            raise ValueError("HTTP status")
        return response.read(2*1024*1024)
def iso(t):
    return datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat()
class DiagnosticError(ValueError):
    pass

def validate_config(cfg,redacted=False):
    receivers={x["name"]:x for x in cfg["receivers"]}
    if len(cfg["receivers"])!=2 or set(receivers)!={"default-log","mitre-correlator"}:
        raise DiagnosticError("RECEIVER_NAMES")
    def configured(receiver):
        fields={k:v for k,v in receiver.items() if k!="name" and v not in (None,[],{})}
        # The running API adds receiver metadata. Only accept a flat label map
        # in that representation; never skip arbitrary notification fields.
        if redacted and "labels" in fields:
            labels=fields["labels"]
            if not isinstance(labels,dict) or not all(isinstance(k,str) and isinstance(v,str) for k,v in labels.items()):
                raise DiagnosticError("RECEIVER_LABELS_TYPE")
            del fields["labels"]
        return fields
    def shape(fields):
        # Only field names from the known API schema, types and list lengths;
        # never print receiver content, URLs, credentials or arbitrary keys.
        import re
        for key,value in sorted(fields.items()):
            label=key if re.fullmatch(r"[a-z][a-z0-9_]{0,63}",key) else "unknown_field"
            size=len(value) if isinstance(value,(dict,list)) else 0
            print("DETAIL: receiver field",label,"type",type(value).__name__,"entries",size,flush=True)
    default=configured(receivers["default-log"])
    if default:
        shape(default)
        raise DiagnosticError("DEFAULT_RECEIVER_NOT_EMPTY")
    receiver=configured(receivers["mitre-correlator"])
    if set(receiver)!={"webhook_configs"} or not isinstance(receiver["webhook_configs"],list) or len(receiver["webhook_configs"])!=1:
        shape(receiver)
        raise DiagnosticError("MITRE_RECEIVER_SHAPE")
    webhook=receiver["webhook_configs"][0]
    url=webhook.get("url")
    if webhook.get("url_file") or webhook.get("send_resolved") is not True:
        raise DiagnosticError("WEBHOOK_SETTINGS")
    if url!="http://mitre-receiver:8000/webhook/alertmanager":
        if not (redacted and url=="<secret>"):
            raise DiagnosticError("WEBHOOK_URL")
    return url

def receiver_selftest():
    import copy
    config={"receivers":[{"name":"default-log"},{"name":"mitre-correlator","webhook_configs":[{"url":"http://mitre-receiver:8000/webhook/alertmanager","send_resolved":True}]}]}
    validate_config(config)
    runtime=copy.deepcopy(config)
    for receiver in runtime["receivers"]:
        receiver["labels"]={"receiver":receiver["name"]}
    validate_config(runtime,redacted=True)
    for field,value in (("email_configs",[{"to":"invalid"}]),("unknown_configs",[{}]),("labels",{"invalid":{"nested":True}})):
        bad=copy.deepcopy(runtime)
        bad["receivers"][0][field]=value
        try:
            validate_config(bad,redacted=True)
        except DiagnosticError:
            pass
        else:
            raise DiagnosticError("SELFTEST_UNSAFE_RECEIVER")
    bad=copy.deepcopy(runtime)
    bad["receivers"][1]["webhook_configs"][0]["url"]="http://invalid.invalid/"
    try:
        validate_config(bad,redacted=True)
    except DiagnosticError:
        pass
    else:
        raise DiagnosticError("SELFTEST_EXTERNAL_WEBHOOK")
    print("PASS: receiver metadata accepted; unknown integrations and external webhook rejected",flush=True)

def main():
    # stdin is the actual Alertmanager config read from its container.
    raw=sys.stdin.read(262145)
    if not raw or len(raw)>262144:
        raise DiagnosticError("SOURCE_CONFIG_SIZE")
    validate_config(yaml.safe_load(raw))
    print("PASS: mounted Alertmanager config contains only the internal MITRE receiver",flush=True)
    status=json.loads(req("/api/v2/status"))
    try:
        url=validate_config(yaml.safe_load(status["config"]["original"]),redacted=True)
    except DiagnosticError as exc:
        if os.environ.get("CJBANK_DIAGNOSTIC_RELOAD")!="1":
            print("REVIEW: active configuration differs from verified mounted configuration; no alert sent",flush=True)
            raise
        print("REVIEW: active receiver contract differs; explicit reload of verified local configuration requested",flush=True)
        url=None
    if url in (None,"<secret>"):
        if os.environ.get("CJBANK_DIAGNOSTIC_RELOAD")!="1":
            raise DiagnosticError("RELOAD_CONFIRMATION_REQUIRED")
        # A redacted status cannot establish the actual webhook destination.
        # Reload only the already verified mounted configuration, on explicit
        # diagnostic invocation, then re-check the running receiver structure.
        reload_req=urllib.request.Request(BASE+"/-/reload",data=b"",method="POST")
        with OPENER.open(reload_req,timeout=10) as response:
            if response.status!=200: raise DiagnosticError("RELOAD_STATUS")
        status=json.loads(req("/api/v2/status"))
        validate_config(yaml.safe_load(status["config"]["original"]),redacted=True)
        print("PASS: verified local configuration reloaded; active receiver contract checked",flush=True)
    else:
        print("PASS: live internal webhook URL verified",flush=True)
    if os.environ.get("CJBANK_ALERT_VALIDATE_ONLY")=="1":
        print("PASS: receiver contract only; no alert injected",flush=True)
        return
    path=Path(os.environ.get("MITRE_EVENTS_FILE","/app/output/events.jsonl"))
    offset=path.stat().st_size if path.exists() else 0
    token=secrets.token_hex(8)
    name="CJBankDiagnostic_"+token
    labels={"alertname":name,"severity":"info","asset":"cjbank-diagnostic","purpose":"diagnostic-test"}
    start=time.time()-5
    def send(end):
        req("/api/v2/alerts",[{"labels":labels,"annotations":{"summary":"CJ Bank local diagnostic only"},"startsAt":iso(start),"endsAt":iso(end)}])
    def wait(state):
        deadline=time.monotonic()+100
        while time.monotonic()<deadline:
            if path.exists():
                with path.open("rb") as f:
                    if f.seek(0,2)<offset:
                        raise ValueError("event file truncated")
                    f.seek(offset)
                    for raw in f:
                        try: row=json.loads(raw)
                        except ValueError: continue
                        if row.get("alert_name")==name and row.get("origin")=="alertmanager" and row.get("purpose")=="diagnostic-test" and row.get("status")==state:
                            print("PASS: diagnostic",state,"persisted in MITRE",flush=True)
                            return
            time.sleep(2)
        raise TimeoutError("delivery")
    try:
        send(start+180)
        wait("firing")
    finally:
        send(time.time()-1)
    wait("resolved")
    print("PASS: local Alertmanager -> MITRE firing/resolved; no external receivers")
    print("LIMIT: direct diagnostic injection, not a Prometheus-originated alert; diagnostic events retained")
if __name__=="__main__":
    try:
        if sys.argv[1:]==["--selftest"]:
            receiver_selftest()
        else:
            main()
    except DiagnosticError as exc:
        print("FAIL diagnostic delivery:",str(exc),file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print("FAIL diagnostic delivery:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)
