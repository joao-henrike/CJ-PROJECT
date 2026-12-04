"""Verify unique diagnostic info markers via Loki; never print log bodies."""
import json
import re
import sys
import time
import urllib.parse
import urllib.request

def main():
    project,started,*markers=sys.argv[1:]
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*",project) or not 2<=len(markers)<=4 or len(set(markers))!=len(markers) or not all(re.fullmatch(r"[0-9a-f]{32}-[0-3]",m) for m in markers):
        raise ValueError("invalid diagnostic input")
    start=int(started)
    if not 0<=time.time()-start<=120: raise ValueError("stale test")
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    pending=set(markers)
    deadline=time.monotonic()+75
    while pending and time.monotonic()<deadline:
        for marker in sorted(pending):
            expr='{job="containers",compose_project="'+project+'",container="accounts-api"} |= "'+marker+'" | json | event="cjbank_log_diagnostic" | purpose="diagnostic-test" | __error__=""'
            url="http://loki:3100/loki/api/v1/query_range?"+urllib.parse.urlencode({"query":expr,"start":(start-2)*10**9,"end":time.time_ns(),"limit":10})
            try:
                with op.open(url,timeout=5) as r: raw=r.read(262145)
                if len(raw)>262144: raise ValueError("response too large")
                d=json.loads(raw)
                if d["status"]!="success" or d["data"]["resultType"]!="streams": raise ValueError("unexpected query response")
                found=False
                for row in d["data"]["result"]:
                    labels=row["stream"]
                    if any(labels.get(k)!=v for k,v in {"job":"containers","compose_project":project,"container":"accounts-api"}.items()): continue
                    for stamp,line in row["values"]:
                        entry=json.loads(line)
                        if entry.get("marker")==marker and entry.get("event")=="cjbank_log_diagnostic" and entry.get("purpose")=="diagnostic-test" and entry.get("level")=="info" and entry.get("service")=="accounts-api" and int(stamp)>=(start-2)*10**9:
                            found=True
                if found:
                    pending.remove(marker)
                    print(f"PASS: diagnostic marker received ({len(markers)-len(pending)}/{len(markers)})",flush=True)
            except OSError:
                pass
        if pending: time.sleep(2)
    if pending: raise SystemExit(f"FAIL: {len(pending)} diagnostic markers not found with dashboard label selector")
    print("PASS: all explicit diagnostic markers matched expected Loki labels and JSON fields")
if __name__=="__main__":
    try: main()
    except Exception as exc:
        print("FAIL diagnostic query:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)
