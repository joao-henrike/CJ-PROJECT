#!/usr/bin/env python3
"""Read-only runtime audit of the local academic CJ Bank observability stack."""
import datetime
import importlib.util
import math
import re
import sys
import time
import urllib.error

spec = importlib.util.spec_from_file_location("probe", "/audit/observability-probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
PROM = "http://prometheus:9090"
APPS = ("frontend", "auth-service", "accounts-api", "payments-service")
JOBS = set(APPS) | {
    "prometheus", "node-exporter", "cadvisor", "alertmanager", "grafana",
    "loki", "alloy", "mitre-receiver", "postgres-exporter", "nginx-exporter",
    "blackbox-exporter", "blackbox-tls", "blackbox-bank-https",
}
COUNTS = {"PASS": 0, "FAIL": 0, "REVIEW": 0}

def result(status, label, details=""):
    COUNTS[status] += 1
    print(f"{status}: {label} {details}".rstrip(), flush=True)

def check(label, fn, status="FAIL"):
    try:
        details = fn()
        result("PASS", label, str(details) if details is not None else "")
    except Exception as exc:
        # Never emit raw responses, URLs containing secrets or credentials.
        result(status, label, type(exc).__name__)

def require(condition):
    if not condition:
        raise ValueError("contract not satisfied")

def query(expr):
    return probe.query(expr)

def scalar(expr):
    rows = query(expr)
    require(len(rows) == 1)
    stamp, value = map(float, rows[0]["value"])
    require(0 <= time.time() - stamp <= 60 and math.isfinite(value))
    return value

def fresh_metric(metric, limit):
    rows = query(metric+'{job="node-exporter"}')
    require(len(rows) == 1 and probe.fresh(rows[0], limit))
    return f"age={time.time()-float(rows[0]['value'][1]):.1f}s"

def main():
    expected = {}
    for line in sys.stdin:
        cid, name = line.strip().split()
        require(probe.ID.fullmatch(cid) and probe.NAME.fullmatch(name))
        require(cid not in expected and name not in expected.values())
        expected[cid] = name
    require(expected)
    project = sys.argv[1]
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", project))
    target_counts = {}
    def targets():
        data = probe.get(PROM+"/api/v1/targets?state=active")
        require(data["status"] == "success")
        rows = data["data"]["activeTargets"]
        require(rows)
        for row in rows:
            job = row["labels"]["job"]
            target_counts[job] = target_counts.get(job, 0) + 1
            require(row["health"] == "up")
            dt = datetime.datetime.fromisoformat(row["lastScrape"].replace("Z","+00:00"))
            require(-1 <= time.time() - dt.timestamp() <= 60)
        require(JOBS <= target_counts.keys())
        return f"{len(rows)} targets UP, {len(target_counts)} jobs"
    check("Prometheus targets and freshness", targets)
    for app in APPS:
        def app_check(app=app):
            replicas = sum(bool(re.fullmatch(re.escape(project+"-"+app+"-")+r"[0-9]+", name)) for name in expected.values())
            require(replicas >= 2 and target_counts.get(app)==replicas)
            require(scalar(f'count(up{{job="{app}"}} == 1)') == replicas)
            require(scalar(f'count(rate(bank_http_workload_requests_total{{job="{app}"}}[2m]))') == replicas)
            return f"{replicas}/{replicas} targets with real workload series"
        check(app, app_check)

    def identity():
        rows = query('cjbank_container_identity_info{job="node-exporter"}')
        found = {}
        for row in rows:
            labels = row["metric"]
            ids = probe.ID.findall(labels["id"])
            require(len(ids)==1 and ids[0] not in found and float(row["value"][1])==1)
            found[ids[0]] = labels["container_name"]
        require(found == expected)
        return f"{len(found)}/{len(expected)} exact Docker identities"
    check("Identity freshness", lambda: fresh_metric("cjbank_container_identity_snapshot_timestamp_seconds",120))
    check("Identity parity", identity)
    def resource_join(metric):
        joined = query(metric+' * on(id) group_left(container_name) cjbank_container_identity_info{job="node-exporter"}')
        names = {r["metric"].get("container_name") for r in joined if math.isfinite(float(r["value"][1]))}
        require(names == set(expected.values()))
        return f"{len(names)}/{len(expected)} named containers"
    check("CPU identity join",lambda: resource_join('sum by(id) (rate(container_cpu_usage_seconds_total{job="cadvisor"}[2m]))'))
    check("Memory identity join",lambda: resource_join('sum by(id) (container_memory_working_set_bytes{job="cadvisor"})'))
    check("Node Exporter textfile parsing",lambda: require(scalar('node_textfile_scrape_error{job="node-exporter"}')==0))
    check("Autoscaler freshness",lambda: fresh_metric("cjbank_autoscaler_cycle_timestamp_seconds",180))
    check("Autoscaler dry-run and success",lambda: require(scalar('cjbank_autoscaler_dry_run{job="node-exporter"}')==1 and scalar('cjbank_autoscaler_cycle_success{job="node-exporter"}')==1))
    check("Autoscaler valid evaluations",lambda: require(scalar('count(cjbank_autoscaler_evaluation_valid{job="node-exporter"} == 1)')==len(APPS)))
    check("PostgreSQL exporter SQL",lambda: require(scalar('pg_up{job="postgres-exporter"}')==1))
    for job in ("blackbox-tls","blackbox-bank-https"):
        check(job,lambda job=job: require(scalar(f'probe_success{{job="{job}"}}')==1))
    for component in ("firewall","gateway","gateway-standby","tls-edge"):
        check("Nginx "+component,lambda component=component: require(scalar(f'nginx_up{{job="nginx-exporter",component="{component}"}}')==1))

    rules = []
    def loaded_rules():
        data = probe.get(PROM+"/api/v1/rules")
        require(data["status"]=="success")
        rules.extend(r for g in data["data"]["groups"] for r in g["rules"])
        require(len(rules)>=16)
        require(all(r.get("health")=="ok" and not r.get("lastError") for r in rules))
        return f"{len(rules)} rules healthy; active delivery not tested"
    check("Prometheus rule evaluation",loaded_rules)
    def identity_rules():
        cpu=[r for r in rules if r.get("name")=="ContainerAltoUsoCPU"]
        require(len(cpu)==1)
        require("cjbank_container_identity_info" in cpu[0].get("query",""))
        require(any("cjbank_container_identity_snapshot_timestamp_seconds" in r.get("query","") for r in rules))
        return "CPU identity mapping and snapshot freshness rules loaded"
    check("Identity alert contract",identity_rules,"REVIEW")
    def ready(url):
        with probe.OPENER.open(url,timeout=5) as response:
            require(response.status==200)
    check("Alertmanager readiness",lambda: ready("http://alertmanager:9093/-/ready"))
    def loki_ready():
        deadline=time.monotonic()+60
        attempts=0
        while True:
            attempts+=1
            try:
                ready("http://loki:3100/ready")
                return f"HTTP 200 after {attempts} attempt(s)"
            except urllib.error.HTTPError as exc:
                # Retry only the explicit transient not-ready status.
                if exc.code!=503 or time.monotonic()>=deadline:
                    raise
                print("INFO: Loki readiness HTTP 503; retrying within startup budget",flush=True)
                time.sleep(min(5,max(0,deadline-time.monotonic())))
    check("Loki readiness",loki_ready)
    check("Grafana database health",lambda: require(probe.get("http://grafana:3000/api/health").get("database")=="ok"))
    print("SUMMARY", " ".join(f"{k}={v}" for k,v in COUNTS.items()))
    print("LIMIT: no synthetic traffic, no active alert injection, no dashboard visual or Zabbix API certification.")
    return 1 if COUNTS["FAIL"] else 2 if COUNTS["REVIEW"] else 0

if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("FAIL audit:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)
