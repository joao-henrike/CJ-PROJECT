#!/usr/bin/env python3
"""Read-only Loki and Alloy diagnostics. Never print log entries or raw responses."""
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

LOKI = "http://loki:3100"
PROM = "http://prometheus:9090"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
LIMIT = 2 * 1024 * 1024

def request(url):
    try:
        with OPENER.open(url, timeout=10) as r:
            status, body = r.status, r.read(LIMIT+1)
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read(8192)
    if len(body)>LIMIT:
        raise ValueError("response too large")
    return status, body

def classify(body):
    # Fixed messages only; never echo arbitrary response text.
    t = body.decode("utf-8", errors="replace").lower()
    for fragment, reason in (
        ("waiting for", "waiting for readiness dependency"),
        ("not ready", "component not ready"),
        ("ring", "ring-related response"),
        ("permission denied", "filesystem permission"),
        ("no space", "storage capacity"),
        ("failed", "component failure"),
        ("starting", "component starting"),
    ):
        if fragment in t:
            return reason
    return "unclassified"

def aggregate(base, endpoint, expression):
    status, body = request(base+endpoint+"?"+urllib.parse.urlencode({"query":expression}))
    if status!=200:
        print("Query HTTP", status, classify(body))
        return None
    data=json.loads(body)
    if data.get("status")!="success":
        return None
    rows=data["data"]["result"]
    if not rows:
        return []
    values=[float(r["value"][1]) for r in rows]
    if not all(math.isfinite(v) and v>=0 for v in values):
        raise ValueError("invalid metric values")
    return values

def main():
    project=sys.argv[1]
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*",project):
        raise ValueError("invalid project")
    status, body=request(LOKI+"/ready")
    print("Loki /ready HTTP",status, "ready" if status==200 else classify(body))
    ready=status==200
    status, body=request(LOKI+"/services")
    print("Loki /services HTTP",status)
    if status==200:
        # Loki versions can return different formats. Count recognized states only.
        text=body.decode("utf-8",errors="replace")
        for state in ("Running","Starting","Stopping","Terminated","Failed","New"):
            n=len(re.findall(r"\b"+state+r"\b",text,re.I))
            if n:
                print("Service state",state,n)
    # Check scrape availability without downloading the potentially large exposition.
    try:
        with OPENER.open(LOKI+"/metrics",timeout=10) as response:
            print("Loki /metrics HTTP",response.status)
    except urllib.error.HTTPError as exc:
        print("Loki /metrics HTTP",exc.code)
    query_ok=False
    for window in ("5m","1h"):
        expr='sum by (container) (count_over_time({compose_project="'+project+'",container!=""}['+window+']))'
        try:
            rows=aggregate(LOKI,"/loki/api/v1/query",expr)
            if rows is None:
                print("Loki query",window,"FAIL")
            elif not rows:
                print("Loki query",window,"NO_DATA")
                query_ok=True
            else:
                print("Loki query",window,"PASS streams",len(rows),"entries",int(sum(rows)))
                query_ok=True
        except (OSError,ValueError,KeyError,TypeError) as exc:
            print("Loki query",window,"FAIL",type(exc).__name__)
    for name in ("loki_write_sent_entries_total","loki_write_dropped_entries_total","loki_write_batch_retries_total"):
        try:
            values=aggregate(PROM,"/api/v1/query",'sum(increase('+name+'{job="alloy"}[5m]))')
            print("Alloy",name, "NO_DATA" if not values else f"delta_5m={sum(values):g}")
        except (OSError,ValueError,KeyError,TypeError) as exc:
            print("Alloy",name,"REVIEW",type(exc).__name__)
    if not ready or not query_ok:
        print("FAIL: Loki functional readiness not confirmed; retain data and investigate.")
        return 1
    print("PASS: Loki readiness and read query; ingestion not independently proven.")
    return 0

if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("FAIL probe",type(exc).__name__,file=sys.stderr)
        sys.exit(1)
