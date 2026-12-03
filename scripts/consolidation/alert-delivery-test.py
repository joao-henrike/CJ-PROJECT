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
def main():
    # Confirm no external receivers in active configuration before injecting.
    status=json.loads(req("/api/v2/status"))
    cfg=yaml.safe_load(status["config"]["original"])
    receivers={x["name"]:x for x in cfg["receivers"]}
    if set(receivers)!={"default-log","mitre-correlator"} or set(receivers["default-log"])!={"name"}:
        raise ValueError("unexpected receivers")
    receiver=receivers["mitre-correlator"]
    if set(receiver)!={"name","webhook_configs"} or len(receiver["webhook_configs"])!=1:
        raise ValueError("unexpected receiver configuration")
    webhook=receiver["webhook_configs"][0]
    if webhook.get("url")!="http://mitre-receiver:8000/webhook/alertmanager" or webhook.get("send_resolved") is not True:
        raise ValueError("unexpected webhook")
    path=Path(os.environ.get("MITRE_EVENTS_FILE","/app/output/events.jsonl"))
    offset=path.stat().st_size if path.exists() else 0
    token=secrets.token_hex(8)
    name="CJBankDiagnostic_"+token
    labels={"alertname":name,"severity":"info","asset":"cjbank-diagnostic","purpose":"diagnostic-test"}
    start=time.time()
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
    try: main()
    except Exception as exc:
        print("FAIL diagnostic delivery:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)
