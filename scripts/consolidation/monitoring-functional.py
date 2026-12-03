#!/usr/bin/env python3
"""Read-only Grafana provisioning and Zabbix history audit; no secret output."""
import base64
import json
import math
from pathlib import Path
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
GRAFANA="http://grafana:3000"
ZABBIX="http://zabbix-web:8080/api_jsonrpc.php"
COUNTS={"PASS":0,"FAIL":0,"REVIEW":0}

def require(condition):
    if not condition:
        raise ValueError("contract not satisfied")

def check(label,fn):
    try:
        detail=fn()
        COUNTS["PASS"]+=1
        print("PASS:",label,detail or "",flush=True)
    except Exception as exc:
        COUNTS["FAIL"]+=1
        print("FAIL:",label,type(exc).__name__,flush=True)

def request(url,headers=None,body=None):
    req=urllib.request.Request(url,headers=headers or {},data=body)
    with OPENER.open(req,timeout=15) as r:
        require(r.status==200)
        raw=r.read(16*1024*1024+1)
        require(len(raw)<=16*1024*1024)
        return json.loads(raw)

def dashboard_model(doc):
    """Normalize classic dashboards and Grafana resource v2 (without changing either)."""
    require(isinstance(doc,dict))
    if "dashboard" in doc:
        doc=doc["dashboard"]
        require(isinstance(doc,dict))
    panels=[]
    if doc.get("kind")=="Dashboard" and str(doc.get("apiVersion","")).startswith("dashboard.grafana.app/"):
        uid=doc["metadata"]["name"]
        spec=doc["spec"]
        title=spec["title"]
        if "elements" in spec:
            for element in spec["elements"].values():
                require(element["kind"]=="Panel")
                p=element["spec"]
                panels.append((p["id"],p["title"]))
        else:
            def walk(items):
                for p in items:
                    panels.append((p["id"],p.get("title","")))
                    walk(p.get("panels",[]))
            walk(spec["panels"])
    else:
        uid=doc["uid"]
        title=doc["title"]
        def walk(items):
            for p in items:
                panels.append((p["id"],p.get("title","")))
                walk(p.get("panels",[]))
        walk(doc["panels"])
    require(isinstance(uid,str) and bool(uid) and isinstance(title,str) and bool(title))
    require(panels and all(type(i) is int and i>0 and isinstance(t,str) for i,t in panels))
    require(len({i for i,t in panels})==len(panels))
    return uid,title,dict(panels)

def dashboard_selftest():
    classic={"uid":"test","title":"Test","panels":[{"id":1,"title":"One"},{"id":2,"title":"Two"}]}
    resource={"apiVersion":"dashboard.grafana.app/v2","kind":"Dashboard","metadata":{"name":"test"},"spec":{"title":"Test","elements":{"panel-1":{"kind":"Panel","spec":{"id":1,"title":"One"}},"panel-2":{"kind":"Panel","spec":{"id":2,"title":"Two"}}}}}
    require(dashboard_model(classic)==dashboard_model(resource)==dashboard_model({"dashboard":classic}))
    for invalid in ({"uid":"test","title":"Test","panels":[]},{"uid":"test","title":"Test","panels":[{"id":1},{"id":1}]}):
        try:
            dashboard_model(invalid)
        except ValueError:
            pass
        else:
            raise ValueError("invalid dashboard accepted")
    print("PASS: classic/v2 normalization, empty and duplicate panel rejection",flush=True)


def grafana(config):
    auth=base64.b64encode((config["grafana_user"]+":"+config["grafana_password"]).encode()).decode()
    def get(path):
        return request(GRAFANA+path,{"Authorization":"Basic "+auth})
    sources={}
    expected={"prometheus":("prometheus","http://prometheus:9090"),"loki":("loki","http://loki:3100"),"zabbix":("alexanderzobnin-zabbix-datasource",ZABBIX)}
    for uid,(typ,url) in expected.items():
        def source(uid=uid,typ=typ,url=url):
            row=get("/api/datasources/uid/"+uid)
            require(row["uid"]==uid and row["type"]==typ and row["url"]==url)
            sources[uid]=row
            return "type and internal URL"
        check("Grafana datasource "+uid,source)
    for uid in ("prometheus","loki"):
        def health(uid=uid):
            row=get("/api/datasources/uid/"+uid+"/health")
            require(str(row.get("status","")).upper()=="OK")
            return "plugin health OK"
        check("Grafana plugin "+uid,health)
    def dashboards():
        dashboard_selftest()
        paths=sorted(Path("/dashboards").glob("*.json"))
        require(paths)
        count=0
        passed=0
        uids=set()
        for p in paths:
            stage="source"
            try:
                source=json.loads(p.read_text())
                uid,title,panels=dashboard_model(source)
                require(uid not in uids)
                uids.add(uid)
                escaped=urllib.parse.quote(uid,safe="")
                stage="live-api"
                if source.get("apiVersion")=="dashboard.grafana.app/v2":
                    endpoints=(
                        "/apis/dashboard.grafana.app/v2/namespaces/default/dashboards/"+escaped,
                        "/api/dashboards/uid/"+escaped,
                    )
                else:
                    endpoints=(
                        "/api/dashboards/uid/"+escaped,
                        "/apis/dashboard.grafana.app/v1/namespaces/default/dashboards/"+escaped,
                    )
                actual=None
                last=None
                for endpoint in endpoints:
                    try:
                        actual=dashboard_model(get(endpoint))
                        break
                    except urllib.error.HTTPError as exc:
                        if exc.code not in (400,404,406,501):
                            raise
                        last=exc
                    except (KeyError,TypeError,ValueError) as exc:
                        last=exc
                if actual is None:
                    raise last or ValueError("dashboard unavailable")
                stage="parity"
                require(actual==(uid,title,panels))
                count+=len(panels)
                passed+=1
                print("DETAIL: dashboard",p.name,"PASS",len(panels),"panel IDs and titles",flush=True)
            except Exception as exc:
                print("DETAIL: dashboard",p.name,"FAIL",stage,type(exc).__name__,flush=True)
        print(f"DETAIL: dashboard inventory {passed}/{len(paths)} dashboards; {count} matched panels",flush=True)
        require(passed==len(paths))
        return f"{passed} provisioned dashboards, {count} panel IDs and titles matching source"
    check("Grafana dashboard inventory",dashboards)

def zabbix(config):
    token=None
    counter=0
    def call(method,params):
        nonlocal counter
        counter+=1
        headers={"Content-Type":"application/json-rpc"}
        if token:
            headers["Authorization"]="Bearer "+token
        row=request(ZABBIX,headers,json.dumps({"jsonrpc":"2.0","method":method,"params":params,"id":counter}).encode())
        require(row.get("id")==counter and "error" not in row and "result" in row)
        return row["result"]
    try:
        version=call("apiinfo.version",[])
        require(isinstance(version,str) and version.startswith("7."))
        token=call("user.login",{"username":"grafana_reader","password":config["zabbix_password"]})
        require(isinstance(token,str) and token)
        COUNTS["PASS"]+=1
        print("PASS: Zabbix API and dedicated reader login",flush=True)
        def history():
            hosts=call("host.get",{"output":["hostid","host","status"],"filter":{"host":["bank-db-mariadb"]}})
            require(len(hosts)==1 and str(hosts[0]["status"])=="0")
            items=call("item.get",{"hostids":[hosts[0]["hostid"]],"output":["itemid","key_","status","state","value_type"]})
            active=[i for i in items if str(i["status"])=="0"]
            supported=[i for i in active if str(i["state"])=="0"]
            ping=[i for i in supported if i["key_"].startswith("mysql.ping[") and str(i["value_type"]) in ("0","3")]
            require(len(ping)==1)
            item=ping[0]
            now=int(time.time())
            points=call("history.get",{"history":int(item["value_type"]),"itemids":[item["itemid"]],"output":["clock","value"],"time_from":now-900,"sortfield":"clock","sortorder":"DESC","limit":1})
            require(len(points)==1 and 0<=now-int(points[0]["clock"])<=900)
            require(math.isfinite(float(points[0]["value"])) and float(points[0]["value"])==1)
            return f"MariaDB ping=1 age={now-int(points[0]['clock'])}s; enabled={len(active)} supported={len(supported)} unsupported={len(active)-len(supported)}"
        check("Zabbix actual MariaDB history",history)
    except Exception as exc:
        COUNTS["FAIL"]+=1
        print("FAIL: Zabbix reader API",type(exc).__name__,flush=True)
    finally:
        if token:
            try:
                call("user.logout",[])
            except Exception:
                COUNTS["REVIEW"]+=1
                print("REVIEW: Zabbix reader logout not confirmed",flush=True)

def main():
    config=json.load(sys.stdin)
    require(set(config)=={"grafana_user","grafana_password","zabbix_password"})
    require(all(isinstance(v,str) and v for v in config.values()))
    grafana(config)
    zabbix(config)
    print("SUMMARY"," ".join(f"{k}={v}" for k,v in COUNTS.items()))
    print("LIMIT: dashboard IDs do not certify rendering or every query; Zabbix ping does not certify every item; no active alert test.")
    return 1 if COUNTS["FAIL"] else 2 if COUNTS["REVIEW"] else 0

if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("FAIL functional monitoring:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)
