"""Read-only Prometheus/LogQL query smoke test for both Grafana dashboard formats."""
import json
import math
from pathlib import Path
import re
import sys
import time
import urllib.parse
import urllib.request

OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))
COUNTS={"DATA":0,"ZERO":0,"NO_EVENTS":0,"NO_MATCH":0,"NO_DATA":0,"REVIEW":0,"FAIL":0}
CACHE={}
def entries(doc):
    if doc.get("kind")=="Dashboard":
        for element in doc["spec"]["elements"].values():
            if element["kind"]!="Panel": continue
            p=element["spec"]
            for q in p.get("data",{}).get("spec",{}).get("queries",[]):
                s=q["spec"]
                if s.get("hidden"): continue
                query=s["query"]
                yield p["id"],s["refId"],query["group"],query["spec"]
    else:
        def walk(panels):
            for p in panels:
                for q in p.get("targets",[]):
                    if q.get("hide"): continue
                    ds=q.get("datasource") or p.get("datasource") or {}
                    typ=ds if isinstance(ds,str) else ds.get("type") or ds.get("uid")
                    yield p["id"],q.get("refId","?"),typ,q
                yield from walk(p.get("panels",[]))
        yield from walk(doc["panels"])
def fetch(base,path,params):
    url=base+path+"?"+urllib.parse.urlencode(params)
    with OPENER.open(url,timeout=8) as r:
        raw=r.read(16*1024*1024+1)
        if len(raw)>16*1024*1024: raise ValueError("response too large")
        d=json.loads(raw)
    if d.get("status")!="success": raise ValueError("query failed")
    return d["data"]
def classify(data):
    typ=data["resultType"]
    rows=data["result"]
    if typ=="streams":
        return "DATA" if any(r.get("values") for r in rows) else "NO_DATA"
    if typ=="scalar": rows=[{"value":rows}]
    elif typ not in ("vector","matrix"): return "REVIEW"
    nums=[]
    for row in rows:
        samples=row.get("values") or ([row["value"]] if "value" in row else [])
        for point in samples:
            val=float(point[1])
            if math.isfinite(val): nums.append(val)
    if not nums: return "NO_DATA"
    return "ZERO" if all(n==0 for n in nums) else "DATA"
def execute(typ,q,now):
    expr=q.get("expr")
    if not isinstance(expr,str) or not expr.strip(): return "REVIEW"
    # Explicit all-replicas view, 15-minute range, 15-second scrape.
    expr=expr.replace("${replica:regex}",".*").replace("$__rate_interval","1m").replace("$__range","15m")
    if re.search(r"\$(?:\{|[A-Za-z_])",expr): return "REVIEW"
    typ=str(typ).lower()
    instant=bool(q.get("instant")) and not q.get("range")
    key=(typ,expr,instant)
    if key in CACHE: return CACHE[key]
    if typ=="prometheus":
        if instant:
            result=fetch("http://prometheus:9090","/api/v1/query",{"query":expr,"time":now})
        else:
            result=fetch("http://prometheus:9090","/api/v1/query_range",{"query":expr,"start":now-900,"end":now,"step":30})
    elif typ=="loki":
        result=fetch("http://loki:3100","/loki/api/v1/query_range",{"query":expr,"start":(now-900)*10**9,"end":now*10**9,"step":30,"limit":1,"direction":"backward"})
    else: return "REVIEW"
    status=classify(result)
    CACHE[key]=status
    return status
PROOF={}
def prom_range(expr,now):
    key=(expr,now)
    if key not in PROOF:
        PROOF[key]=fetch("http://prometheus:9090","/api/v1/query_range",{"query":expr,"start":now-900,"end":now,"step":30})
    return PROOF[key]

def instance_samples(expr,now):
    data=prom_range(expr,now)
    if data.get("resultType")!="matrix": return {}
    rows={}
    expected=set(range(now-900,now+1,30))
    for row in data["result"]:
        instance=row["metric"].get("instance")
        if not instance or instance in rows: return {}
        samples={int(t):float(v) for t,v in row["values"]}
        if set(samples)!=expected or not all(math.isfinite(v) for v in samples.values()): return {}
        rows[instance]=samples
    return rows

def zero_counter_proof(metric,window,now,minimum_labels):
    # Every expected replica must be continuously represented and healthy.
    # No fallback to vector(0), no fabricated latency, no missing-series masking.
    up=instance_samples('up{job="accounts-api"}',now)
    if len(up)<2 or not all(v==1 for samples in up.values() for v in samples.values()):
        return False
    up_age=instance_samples('time() - timestamp(up{job="accounts-api"})',now)
    metric_age=instance_samples("max by(instance) (time() - timestamp("+metric+"))",now)
    coverage=instance_samples("count by(instance) (rate("+metric+"["+window+"]))",now)
    rates=instance_samples("sum by(instance) (rate("+metric+"["+window+"]))",now)
    if any(set(rows)!=set(up) for rows in (up_age,metric_age,coverage,rates)): return False
    if not all(0<=v<=45 for rows in (up_age,metric_age) for samples in rows.values() for v in samples.values()): return False
    if not all(v>=minimum_labels for samples in coverage.values() for v in samples.values()): return False
    return all(v==0 for samples in rates.values() for v in samples.values())

def explain_empty(filename,pid,ref,typ,q,now):
    # Scope explanations to known current panel expressions. Changes to the
    # expressions require explicit review, not automatic exemption.
    expr=q.get("expr","")
    ratio={
        ("disponibilidade-servicos.json",3):"15m",
        ("overview.json",3):"5m",
        ("transacoes-bancarias.json",8):"5m",
    }
    window=ratio.get((filename,pid))
    if window and ref=="A":
        expected='100 * sum(rate(bank_transfers_total{status="success"}['+window+'])) / (sum(rate(bank_transfers_total['+window+'])) > 0)'
        if expr==expected and classify(prom_range('bank_transfers_total{job!="accounts-api"}',now))=="NO_DATA" and zero_counter_proof('bank_transfers_total{job="accounts-api"}',window,now,2):
            return "NO_EVENTS","transfer denominator zero on all observed healthy replicas"
    if filename!="pqc-security.json": return "NO_DATA","unexplained absence"
    if pid==7 and ref=="A":
        expected='100 * sum(increase(cjbank_pqc_receipts_total{job="accounts-api",instance=~"$'+'{replica:regex}",result="signed"}[$__range])) / (sum(increase(cjbank_pqc_receipts_total{job="accounts-api",instance=~"$'+'{replica:regex}"}[$__range])) > 0)'
        if expr==expected and zero_counter_proof('cjbank_pqc_receipts_total{job="accounts-api"}',"15m",now,3):
            return "NO_EVENTS","no observed receipt attestation requests; ratio undefined"
    if pid in (16,19):
        quantile={"A":"0.5","B":"0.95","C":"0.99"}.get(ref) if pid==16 else ("0.95" if ref=="A" else None)
        if quantile:
            labels='job="accounts-api",instance=~"$'+'{replica:regex}",rota=~".*(signed-receipt|/pqc/receipt-key)$"'
            buckets="bank_http_request_duration_seconds_bucket{"+labels+"}"
            count="bank_http_request_duration_seconds_count{"+labels+"}"
            if pid==16:
                expected="histogram_quantile("+quantile+", sum by (le) (rate("+buckets+"[$__rate_interval]))) and on() (sum (rate("+count+"[$__rate_interval])) > 0)"
            else:
                expected="histogram_quantile("+quantile+", sum by (le,instance) (rate("+buckets+"[$__rate_interval]))) and on(instance) (sum by (instance) (rate("+count+"[$__rate_interval])) > 0)"
            metric='bank_http_request_duration_seconds_count{job="accounts-api",rota=~".*(signed-receipt|/pqc/receipt-key)$"}'
            if expr==expected and zero_counter_proof(metric,"1m",now,16):
                return "NO_EVENTS","no observed requests on initialized PQC routes; latency undefined"
    if pid==22 and ref=="A" and expr=='ALERTS{alertname="PQCReceiptSigningErrors"}':
        data=fetch("http://prometheus:9090","/api/v1/rules",{})
        rules=[r for g in data["groups"] for r in g["rules"] if r.get("name")=="PQCReceiptSigningErrors"]
        if len(rules)==1 and rules[0].get("health")=="ok" and not rules[0].get("lastError") and rules[0].get("state")=="inactive":
            return "NO_MATCH","rule healthy and inactive; no alert samples returned"
    if pid==23 and ref=="A" and expr=='{job="containers",compose_project="cj-project",container="accounts-api"} |= "pqc_receipt_error" | json | event="pqc_receipt_error" | __error__=""':
        data=fetch("http://loki:3100","/loki/api/v1/query_range",{"query":'{job="containers",compose_project="cj-project",container="accounts-api"}',"start":(now-900)*10**9,"end":now*10**9,"limit":1,"direction":"backward"})
        if classify(data)=="DATA":
            return "NO_MATCH","source logs present; no matching error entries returned"
    return "NO_DATA","unexplained absence or insufficient source coverage"

def main():
    now=int(time.time())
    paths=sorted(Path("/dashboards").glob("*.json"))
    if not paths: raise ValueError("no dashboards")
    for p in paths:
        counts=dict.fromkeys(COUNTS,0)
        for pid,ref,typ,q in entries(json.loads(p.read_text())):
            try:
                status=execute(typ,q,now)
                if status=="NO_DATA":
                    status,reason=explain_empty(p.name,pid,ref,typ,q,now)
                    print("EVIDENCE:",p.name,"panel",pid,"query",ref,status,reason,flush=True)
            except Exception as exc:
                status="FAIL"
                print("DETAIL:",p.name,"panel",pid,"query",ref,"FAIL",type(exc).__name__,flush=True)
            if status in ("NO_DATA","REVIEW"):
                print("DETAIL:",p.name,"panel",pid,"query",ref,status,flush=True)
            counts[status]+=1; COUNTS[status]+=1
        print("DASHBOARD",p.name," ".join(f"{k}={v}" for k,v in counts.items()),flush=True)
    print("SUMMARY"," ".join(f"{k}={v}" for k,v in COUNTS.items()),"unique successful queries",len(CACHE))
    print("LIMIT: source query smoke, all replicas, 15m; no rendering or exact Grafana transformation certification. ZERO is data; NO_EVENTS/NO_MATCH are evidenced empty results, never numeric zero. Missing coverage remains NO_DATA.")
    return 1 if COUNTS["FAIL"] else 2 if COUNTS["NO_DATA"] or COUNTS["REVIEW"] else 0
if __name__=="__main__":
    try: sys.exit(main())
    except Exception as exc:
        print("FAIL panel audit:",type(exc).__name__,file=sys.stderr); sys.exit(1)
