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
COUNTS={"DATA":0,"ZERO":0,"NO_DATA":0,"REVIEW":0,"FAIL":0}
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
def main():
    now=int(time.time())
    paths=sorted(Path("/dashboards").glob("*.json"))
    if not paths: raise ValueError("no dashboards")
    for p in paths:
        counts=dict.fromkeys(COUNTS,0)
        for pid,ref,typ,q in entries(json.loads(p.read_text())):
            try: status=execute(typ,q,now)
            except Exception as exc:
                status="FAIL"
                print("DETAIL:",p.name,"panel",pid,"query",ref,"FAIL",type(exc).__name__,flush=True)
            if status in ("NO_DATA","REVIEW"):
                print("DETAIL:",p.name,"panel",pid,"query",ref,status,flush=True)
            counts[status]+=1; COUNTS[status]+=1
        print("DASHBOARD",p.name," ".join(f"{k}={v}" for k,v in counts.items()),flush=True)
    print("SUMMARY"," ".join(f"{k}={v}" for k,v in COUNTS.items()),"unique successful queries",len(CACHE))
    print("LIMIT: source query smoke, all replicas, 15m; no rendering or exact Grafana transformation certification. ZERO is data, NO_DATA is not zero.")
    return 1 if COUNTS["FAIL"] else 2 if COUNTS["NO_DATA"] or COUNTS["REVIEW"] else 0
if __name__=="__main__":
    try: sys.exit(main())
    except Exception as exc:
        print("FAIL panel audit:",type(exc).__name__,file=sys.stderr); sys.exit(1)
