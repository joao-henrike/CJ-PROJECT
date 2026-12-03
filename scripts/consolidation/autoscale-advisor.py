#!/usr/bin/env python3
"""Dry-run evaluator; no Docker socket, subprocess, or replica changes.

Input: minimal facts produced by trusted orchestration for this invocation.
Uses the existing decision functions and the real Prometheus API.
Does not overwrite autoscaler.prom until the new writer is homologated.
"""
import importlib.util
import json
import math
import sys
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location("policy", "/policy/autoscale-local.py")
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)
policy.PROM = "http://prometheus:9090"
SERVICES = policy.SERVICES

def inventory(raw):
    rows = json.loads(raw) if raw.lstrip().startswith("[") else [json.loads(x) for x in raw.splitlines() if x.strip()]
    out = {}
    for service in SERVICES:
        group = [r for r in rows if r.get("Service") == service]
        out[service] = {
            "total": len(group),
            "running": sum(r.get("State") == "running" for r in group),
            "healthy": sum(r.get("State") == "running" and r.get("Health") == "healthy" for r in group),
        }
    return out

def sanitize_config(cfg):
    services = cfg["services"]
    return {
        "project": cfg["name"],
        "desired": {s: int(services[s].get("deploy", {}).get("replicas", 1)) for s in SERVICES},
        "pools": {s: int(services[s]["environment"]["DB_POOL_MAX_SIZE"]) for s in policy.DB_SERVICES},
    }

def evaluate(data):
    now = time.time()
    age = now - data["captured_at"]
    if not 0 <= age <= 30:
        raise ValueError("stale inventory")
    cfg = data["config"]
    counts = data["counts"]
    maximum, threshold, reserve = 4, 20.0, 20
    capacity = int(data["db_capacity"])
    pools = cfg["pools"]
    if capacity <= 0 or any(not 1 <= x <= 1024 for x in pools.values()):
        raise ValueError("invalid capacity")
    if any(not 1 <= cfg["desired"][s] <= 100 for s in SERVICES):
        raise ValueError("invalid desired count")
    if set(counts) != set(SERVICES):
        raise ValueError("unexpected service inventory")
    if data["legacy_running"] or not data["pqc_edge"]:
        raise ValueError("legacy controller active or TLS mode diverges")
    m = {}
    r = lambda n,v,s=None: policy.record(m,n,v,s)
    r("dry_run", 1)
    r("cycle_success", 0)
    r("cycle_timestamp_seconds", now)
    memory = policy.query('node_memory_MemAvailable_bytes{job="node-exporter"}')
    memory_age = policy.query('time() - timestamp(node_memory_MemAvailable_bytes{job="node-exporter"})')
    if not 0 <= memory_age <= 45 or memory < 0:
        raise ValueError("host memory metrics stale")
    committed = sum(max(counts[s]["total"],cfg["desired"][s])*pools[s] for s in policy.DB_SERVICES)
    r("host_available_memory_bytes", memory)
    r("db_reserved_connections", committed)
    r("db_max_connections", capacity)
    r("db_reserve_connections", reserve)
    print(f"DB committed={committed} capacity={capacity} reserve={reserve}; memory MiB={int(memory/1048576)}")
    valid=0
    for s in SERVICES:
        c=counts[s]
        running, healthy, total = (int(c[k]) for k in ("running","healthy","total"))
        if not 0 <= healthy <= running <= total:
            raise ValueError("invalid replica counts")
        r("running_replicas",running,s)
        r("healthy_replicas",healthy,s)
        r("maximum_replicas",maximum,s)
        r("rps_threshold",threshold,s)
        r("evaluation_valid",0,s)
        if memory < 1024**3 or total != running or healthy != running or running < 2:
            print("HOLD unavailable/unhealthy replicas or memory:",s)
            continue
        try:
            selector='{job="'+s+'"}'
            scraped=policy.query("count(up"+selector+" == 1)")
            all_targets=policy.query("count(up"+selector+")")
            scrape_age=policy.query("max(time() - timestamp(up"+selector+"))")
            r("scraped_replicas",scraped,s)
            if scraped != all_targets or scraped != running or not 0 <= scrape_age <= 45:
                raise ValueError("incomplete discovery")
            rps=policy.workload_rps(s,running)
            sat=0.0 if s=="frontend" else policy.backend_saturation(s,running)
            if rps<0 or sat<0:
                raise ValueError("negative metrics")
            budget=committed+pools.get(s,0)+reserve<=capacity
            decision=policy.choose_scale(running=running,healthy=healthy,scraped=scraped,rps=rps,saturation=sat,maximum=maximum,threshold=threshold,db_budget_ok=budget)
            r("rps",rps,s)
            r("rps_per_replica",rps/running,s)
            if s!="frontend":
                r("saturation",sat,s)
            r("db_budget_ok",budget,s)
            r("evaluation_valid",1,s)
            r("decision_scale_out",decision,s)
            r("recommended_replicas",running+1 if decision else running,s)
            valid+=1
            print(f"{s}: running={running} healthy={healthy} scraped={scraped:g} rps={rps:.4f} db_budget={budget} recommendation={'scale-out' if decision else 'hold'}")
        except (OSError,ValueError,KeyError,RuntimeError) as exc:
            print("REVIEW: metrics unavailable for",s,type(exc).__name__)
    r("cycle_success",valid==len(SERVICES))
    print(f"valid evaluations: {valid}/{len(SERVICES)}")
    # Only preview the exact textfile schema. Do not publish on the main stack.
    rendered=policy.render_metrics(m)
    if not rendered.endswith("\n"):
        raise ValueError("metric rendering failed")
    print("PASS: real decision preview; no Docker mutation or production metric writes")
    return 0 if valid==len(SERVICES) else 2

def main():
    mode=sys.argv[1]
    if mode=="config":
        print(json.dumps(sanitize_config(json.load(sys.stdin))))
    elif mode=="inventory":
        raw=sys.stdin.read()
        rows=json.loads(raw) if raw.lstrip().startswith("[") else [json.loads(x) for x in raw.splitlines() if x.strip()]
        print(json.dumps({"counts":inventory(raw),"legacy_running":any(r.get("Service")=="autoscaler" and r.get("State")=="running" for r in rows)}))
    elif mode=="evaluate":
        return evaluate(json.load(sys.stdin))
    else:
        raise ValueError("unknown mode")
    return 0

if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("FAIL advisor:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)
