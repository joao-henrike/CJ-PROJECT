#!/usr/bin/env python3
"""Finite system benchmark for the local academic lab, using existing capped Pix load."""
import argparse
import collections
import http.client
import importlib.util
import json
import math
import os
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

load = module("capacity_load", "test-pix-pqc-load.py")
autoscale = module("capacity_controller", "autoscale-local.py")
live = load.live
JOBS = ("frontend", "auth-service", "accounts-api", "payments-service")
CORE = JOBS + ("db", "firewall", "gateway", "gateway-standby", "tls-edge")
MONITOR = ("prometheus", "alertmanager", "node-exporter", "cadvisor", "grafana", "loki",
           "alloy", "zabbix-db", "zabbix-server", "zabbix-web", "zabbix-agent2")
QUERIES = {
    "up_by_job": 'sum by(job)(up)',
    "targets_by_job": 'count by(job)(up)',
    "http_total_by_replica": 'sum by(job,instance)(bank_http_requests_total{rota!~"/health|/metrics"})',
    "http_rps_by_replica": 'sum by(job,instance)(rate(bank_http_requests_total{rota!~"/health|/metrics"}[2m]))',
    "http_5xx_rps_by_job": 'sum by(job)(rate(bank_http_requests_total{status=~"5.."}[2m]))',
    "http_p95_seconds_by_job": 'histogram_quantile(0.95,sum by(job,le)(rate(bank_http_request_duration_seconds_bucket[2m])))',
    "inflight_by_replica": 'bank_http_inflight_requests',
    "capacity_by_replica": 'bank_http_inflight_capacity',
    "overload_total": 'bank_http_overload_rejections_total',
    "pqc_signatures_total": 'cjbank_pqc_receipts_total',
    "pqc_enabled_by_replica": 'cjbank_pqc_receipt_enabled',
    "transfer_total": 'bank_transfers_total',
    "host_cpu_busy_ratio": '1-avg(rate(node_cpu_seconds_total{mode="idle"}[2m]))',
    "host_available_memory_bytes": 'node_memory_MemAvailable_bytes',
    "host_disk_read_bytes_s": 'rate(node_disk_read_bytes_total[2m])',
    "host_disk_write_bytes_s": 'rate(node_disk_written_bytes_total[2m])',
    "host_network_rx_bytes_s": 'rate(node_network_receive_bytes_total[2m])',
    "host_network_tx_bytes_s": 'rate(node_network_transmit_bytes_total[2m])',
}
ENDPOINTS = {"prometheus": (9090, "/-/ready"), "alertmanager": (9093, "/-/ready"),
             "grafana": (3001, "/api/health"), "loki": (3100, "/ready"),
             "zabbix-web": (8082, "/")}
SQL = """
SHOW GLOBAL STATUS WHERE Variable_name IN
('Threads_connected','Threads_running','Max_used_connections','Connections','Aborted_connects',
 'Innodb_row_lock_current_waits','Innodb_row_lock_waits','Innodb_row_lock_time',
 'Innodb_deadlocks','Innodb_buffer_pool_reads','Innodb_buffer_pool_read_requests',
 'Innodb_data_reads','Innodb_data_writes','Innodb_os_log_written','Slow_queries','Uptime');
SELECT 'max_connections',@@max_connections;
SELECT 'table_indexes',TABLE_NAME,INDEX_NAME,SEQ_IN_INDEX,COLUMN_NAME
 FROM information_schema.STATISTICS
 WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME IN ('transactions','scheduled_transfers')
 ORDER BY TABLE_NAME,INDEX_NAME,SEQ_IN_INDEX;
EXPLAIN SELECT id FROM transactions WHERE source_account_id=1 AND kind='transfer'
 ORDER BY created_at DESC LIMIT 20;
EXPLAIN SELECT id FROM transactions WHERE dest_account_id=1 AND kind='transfer'
 ORDER BY created_at DESC LIMIT 20;
EXPLAIN SELECT id FROM scheduled_transfers WHERE customer_id=1
 ORDER BY scheduled_for DESC,id DESC LIMIT 20;
"""

def dc(*args, timeout=25, raw=None):
    return subprocess.run(live.DC + list(args), input=raw, text=True, cwd=ROOT,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          timeout=timeout, check=True).stdout

def rows():
    records = autoscale.parse_rows(dc("ps", "--all", "--format", "json"))
    return [{k: r.get(k) for k in ("ID","Name","Service","State","Health","ExitCode")} for r in records]

def count_healthy(records, service):
    group = [r for r in records if r["Service"] == service]
    healthy = sum(r["State"] == "running" and r["Health"] == "healthy" for r in group)
    return healthy, len(group)

def mem_available_mib():
    for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    raise RuntimeError("MemAvailable indisponivel")

def host():
    vals = {}
    for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
        k, v = line.split(":",1)
        if k in ("MemTotal","MemAvailable","SwapTotal","SwapFree"):
            vals[k+"_kib"] = int(v.split()[0])
    usage = shutil.disk_usage(ROOT)
    pressure = {}
    for resource in ("cpu", "io", "memory"):
        try:
            pressure[resource] = pathlib.Path(f"/proc/pressure/{resource}").read_text().strip()
        except OSError:
            pressure[resource] = None
    return {"cpu_count": os.cpu_count(), "load_average": list(os.getloadavg()), "pressure": pressure,
            "memory": vals, "project_filesystem_free_bytes": usage.free,
            "project_filesystem_total_bytes": usage.total}

def prometheus(expr):
    conn = http.client.HTTPConnection("127.0.0.1", 9090, timeout=4)
    try:
        conn.request("GET","/api/v1/query?"+urllib.parse.urlencode({"query":expr}))
        response = conn.getresponse()
        if response.status != 200:
            return {"status":"unavailable","http":response.status}
        data = json.loads(response.read(4_000_000))
        if data.get("status") != "success":
            return {"status":"unavailable"}
        values = []
        for row in data["data"]["result"]:
            value = float(row["value"][1])
            if math.isfinite(value):
                values.append({"labels":row["metric"],"value":value})
        return {"status": "ok" if values else "no_series", "values":values}
    except (OSError, ValueError, KeyError, http.client.HTTPException):
        return {"status":"unavailable"}
    finally:
        conn.close()

def probes():
    out = {}
    for name,(port,path) in ENDPOINTS.items():
        conn = http.client.HTTPConnection("127.0.0.1",port,timeout=4)
        try:
            conn.request("GET", path)
            response=conn.getresponse()
            out[name]={"http":response.status, "ok":response.status in (200,301,302,303,307,308)}
        except (OSError,http.client.HTTPException):
            out[name]={"ok":False}
        finally:
            conn.close()
    for name in ("auth","accounts","payments"):
        try:
            body=live.request("GET",f"/api/{name}/health")
            out[name+"_api"]={"ok":body.get("status")=="ok"}
        except Exception:
            out[name+"_api"]={"ok":False}
    # Standby routing only; do not stop the primary gateway.
    try:
        dc("exec","-T","firewall","wget","-q","-O","/dev/null",
           "http://127.0.0.1:8081/api/accounts/health",timeout=8)
        out["manual_standby_route"]={"ok":True}
    except (OSError,subprocess.SubprocessError):
        out["manual_standby_route"]={"ok":False}
    return out

def db_snapshot():
    try:
        raw=dc("exec","-T","db","sh","-ec",
               'export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"; exec mariadb --protocol=socket -uroot --database="$MARIADB_DATABASE" --batch',
               raw=SQL,timeout=20)
        return {"status":"ok","read_only_sql":raw}
    except (OSError,subprocess.SubprocessError):
        return {"status":"unavailable"}

def snapshot(label):
    return {"label":label,"timestamp":time.time(),"host":host(),"services":rows(),
            "docker_stats":load.docker_sample(),
            "metrics":{name:prometheus(expr) for name,expr in QUERIES.items()},
            "db":db_snapshot(),"probes":probes()}

def sampled(stop, output):
    while not stop.is_set():
        try:
            output.append({"timestamp":time.time(),"host":host(),"docker_stats":load.docker_sample(),
                           "services":rows()})
        except Exception as exc:
            output.append({"sampling_error":type(exc).__name__})
        stop.wait(15)

def benchmark(label, folder):
    samples=[]
    stop=threading.Event()
    thread=threading.Thread(target=sampled,args=(stop,samples),daemon=True)
    thread.start()
    # Fixed longer local profile, maximum five simultaneous workflows.
    command=[sys.executable,str(ROOT/"scripts/test-pix-pqc-load.py"),"--apply","--system-profile"]
    with (folder/(label+".log")).open("w",encoding="utf-8") as log:
        try:
            result=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=240)
        finally:
            stop.set()
            thread.join(timeout=35)
    raw=(folder/(label+".log")).read_text()
    match=re.search(r"^Relatorio: (/tmp/cj-pix-pqc-load-[A-Za-z0-9_]+\.json)$",raw,re.M)
    data=json.loads(pathlib.Path(match.group(1)).read_text()) if match else {}
    data.update({"exit_code":result.returncode,"resource_samples":samples})
    (folder/(label+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print(f"{label}: exit={result.returncode}, status={data.get('status','unknown')}",flush=True)
    return data

def guard():
    if mem_available_mib() < 1024:
        raise RuntimeError("Menos de 1 GiB de RAM disponivel; teste interrompido.")
    if shutil.disk_usage(ROOT).free < 2*1024**3:
        raise RuntimeError("Menos de 2 GiB de espaco disponivel; teste interrompido.")
    r=rows()
    if any(x["Service"]=="autoscaler" and x["State"]=="running" for x in r):
        raise RuntimeError("Autoscaler legado ativo; nao executar controladores concorrentes.")
    for service in CORE:
        healthy,total=count_healthy(r,service)
        if not total or healthy!=total:
            raise RuntimeError(f"Servico principal nao saudavel: {service}")
    return r

def wait_discovery(expected, seconds=90):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        healthy,total=count_healthy(rows(),"accounts-api")
        metric=prometheus('count(up{job="accounts-api"} == 1)')
        vals=metric.get("values",[])
        if healthy==total==expected and len(vals)==1 and vals[0]["value"]==expected:
            return True
        time.sleep(5)
    return False

def scale_once(apply, baseline):
    # Intentionally low laboratory threshold demonstrates control loop with modest
    # load. It is NOT the production setting (20 RPS/replica by default).
    maximum=baseline+1
    if baseline not in (1,2,3):
        return {"status":"SKIP","reason":"baseline outside controlled 1-3 replicas"}
    if mem_available_mib()<2048:
        return {"status":"SKIP","reason":"less than 2 GiB host memory available for scale-out"}
    if not wait_discovery(baseline,45):
        return {"status":"SKIP","reason":"healthy discovery not confirmed"}
    command=[sys.executable,str(ROOT/"scripts/autoscale-local.py"),"--mode","pqc","--sudo",
             "--service","accounts-api","--max-replicas",str(maximum),
             "--rps-per-replica","0.1"]
    def invoke(args):
        r=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,timeout=120)
        return {"rc":r.returncode,"events":autoscale.parse_rows(r.stdout)}
    dry=invoke(command)
    result={"status":"DRY_RUN","baseline":baseline,"test_threshold_rps_per_replica":0.1,"dry":dry}
    if dry["rc"] or not any(e.get("event")=="scale_out" for e in dry["events"]):
        result.update(status="SKIP",reason="controller did not propose scale-out with real metrics")
        return result
    if not apply:
        return result
    if count_healthy(guard(),"accounts-api")!=(baseline,baseline):
        return {**result,"status":"SKIP","reason":"replica count changed since baseline"}
    actual=invoke(command+["--apply"])
    result["apply"]=actual
    if actual["rc"] or not any(e.get("event")=="scale_out" and e.get("to_replicas")==maximum for e in actual["events"]):
        result["status"]="FAIL"
        return result
    result["status"]="PASS" if wait_discovery(maximum,90) else "FAIL"
    result["after_counts"]=count_healthy(rows(),"accounts-api")
    return result

def replica_activity(before, after):
    # Counters include the existing lab load-generator; not proof of routing
    # specific benchmark requests. Missing/new counters are reported explicitly.
    def extract(snap):
        rows = snap.get("metrics", {}).get("http_total_by_replica", {}).get("values", [])
        return {r["labels"].get("instance"): r["value"] for r in rows
                if r["labels"].get("job") == "accounts-api"}
    old, new = extract(before), extract(after)
    return [{"instance": i, "before": old.get(i), "after": value,
             "increase": round(value-old[i], 2) if i in old and value >= old[i] else None}
            for i, value in sorted(new.items())]


def telemetry_gaps(snap):
    missing = []
    if not snap.get("docker_stats"):
        missing.append("docker_stats")
    for key in ("up_by_job","targets_by_job","http_total_by_replica",
                "pqc_enabled_by_replica","host_cpu_busy_ratio","host_available_memory_bytes"):
        if snap.get("metrics", {}).get(key, {}).get("status") != "ok":
            missing.append(key)
    for service in MONITOR:
        if not any(r["Service"]==service and r["State"]=="running" for r in snap["services"]):
            missing.append("service:" + service)
    return missing


def summary_file(report, folder):
    lines=["# CJ BANK — capacidade do laboratorio","",
           f"Resultado: {report['status']}","",
           "Carga finita sobre dados ficticios; nao demonstra capacidade maxima nem HA.",""]
    for label in ("baseline","after_scale"):
        data=report.get(label)
        if not data:
            continue
        lines.extend([f"## {label}","",
                      "| Fluxos/s alvo | Pix OK | HTTP/s | P95 ms | P99 ms | Erros |",
                      "|---:|---:|---:|---:|---:|---:|"])
        for s in data.get("stages",[]):
            lines.append("| {} | {} | {} | {} | {} | {} |".format(s["target_workflows_s"],s["succeeded"],
                         s["http_attempts_s"],s["http_latency"]["p95_ms"],s["http_latency"]["p99_ms"],s["failed"]))
        lines.append("")
    for name in ("preflight_blockers","scale","standby","optimization","comparison","telemetry_gaps","accounts_replica_activity","distribution_observed"):
        lines.extend([f"## {name}","",json.dumps(report.get(name,{}),ensure_ascii=False),""])
    lines.extend(["## Limites","",
                  "A capacidade por segundo e observada, nao extrapolacao sustentada. Carga de fundo e cache afetam comparacao.",
                  "PQC medido junto com novo processo OpenSSL por requisicao. Amostras Docker nao sao picos garantidos.",
                  "Nao ha failover forcado, scale-in automatico, teste de disco destrutivo, publicacao ou ajuste de indices.",
                  "PQC interno, HA multinode, recuperacao de backup, Mobile, browser e integracoes externas nao validados."])
    (folder/"summary.md").write_text("\n".join(lines)+"\n",encoding="utf-8")

def compare(a,b):
    out=[]
    for x,y in zip(a.get("stages",[]),b.get("stages",[])):
        if x["target_workflows_s"]!=y["target_workflows_s"]:
            continue
        v=x["http_latency"]["p95_ms"]
        w=y["http_latency"]["p95_ms"]
        out.append({"target_workflows_s":x["target_workflows_s"],"p95_before_ms":v,"p95_after_ms":w,
                    "p95_change_pct":round((w-v)/v*100,2) if v and w is not None else None,
                    "throughput_before":x["workflows_s"],"throughput_after":y["workflows_s"]})
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true")
    parser.add_argument("--apply-scale",action="store_true",help="permit at most one accounts-api replica addition")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    if args.check:
        assert autoscale.choose_scale(running=2,healthy=2,scraped=2,rps=1,saturation=0.1,
                                      maximum=3,threshold=.1,db_budget_ok=True)
        assert not autoscale.choose_scale(running=2,healthy=1,scraped=2,rps=1,saturation=.1,
                                          maximum=3,threshold=.1,db_budget_ok=True)
        assert sum(n for _,n in load.STAGES)==70
        assert sum(n for _,n in load.SYSTEM_STAGES)==240
        assert "DROP" not in SQL and "DELETE" not in SQL
        assert compare({"stages":[]},{"stages":[]})==[]
        print("PASS: system benchmark static contracts")
        return
    if not args.apply:
        parser.error("--apply somente em laboratorio proprio/autorizado, dados ficticios")
    folder=pathlib.Path(tempfile.mkdtemp(prefix="cj-system-capacity-"))
    report={"schema":"cjbank.system-capacity.v1","status":"FAIL","apply_scale":args.apply_scale,
            "scope":"loopback only; finite workload; no public targets"}
    print("Relatorios:",folder,flush=True)
    try:
        subprocess.run(["sudo","-v"],check=True)
        original=guard()
        baseline=count_healthy(original,"accounts-api")[0]
        live.request("GET","/tls-health")
        report["before"]=snapshot("before")
        initial=report["before"]
        blockers=[]
        for name in ("prometheus","loki"):
            if not initial["probes"].get(name,{}).get("ok"):
                blockers.append(name+" indisponivel")
        if initial["metrics"]["up_by_job"]["status"]!="ok":
            blockers.append("Prometheus sem metricas up")
        current=host()
        if current["load_average"][0] > 2 * (current["cpu_count"] or 1):
            blockers.append("load average acima de duas vezes o numero de CPUs; investigar CPU/IO antes de medir")
        report["preflight_blockers"]=blockers
        if blockers:
            raise RuntimeError("Preflight bloqueado: "+"; ".join(blockers))
        report["baseline"]=benchmark("baseline",folder)
        if report["baseline"].get("status")!="PASS":
            raise RuntimeError("benchmark baseline falhou; nao escalar")
        guard()
        report["after_baseline"]=snapshot("after_baseline")
        # Scrape interval 15s; allow real requests from baseline to appear in Prometheus.
        time.sleep(18)
        report["scale"]=scale_once(args.apply_scale,baseline)
        print("Autoscaling:",json.dumps(report["scale"],ensure_ascii=False),flush=True)
        if report["scale"]["status"]=="FAIL":
            raise RuntimeError("scale-out/discovery nao confirmado; nao aplicar nova carga")
        if report["scale"]["status"]=="PASS":
            guard()
            report["before_scaled_load"]=snapshot("before_scaled_load")
            report["after_scale"]=benchmark("after_scale",folder)
            if report["after_scale"].get("status")!="PASS":
                raise RuntimeError("benchmark apos escala falhou")
            report["comparison"]=compare(report["baseline"],report["after_scale"])
            time.sleep(18)
        report["after"]=snapshot("after")
        report["telemetry_gaps"]=telemetry_gaps(report["after"])
        if "before_scaled_load" in report:
            report["accounts_replica_activity"]=replica_activity(report["before_scaled_load"],report["after"])
            observed = [r for r in report["accounts_replica_activity"] if r["increase"] is not None and r["increase"] > 0]
            report["distribution_observed"]=len(observed)==baseline+1
        else:
            report["distribution_observed"]=False
        report["standby"]={"status":"route_check_only","probe":report["after"]["probes"]["manual_standby_route"]}
        report["optimization"]={"status":"read_only_explain","db_snapshot":report["after"]["db"]["status"]}
        report["monitoring"]={n:report["after"]["probes"].get(n,{"ok":None}) for n in ENDPOINTS}
        report["status"]="PASS" if report["scale"]["status"]=="PASS" else "PARTIAL"
        if (any(not v["ok"] for v in report["after"]["probes"].values()) or report["after"]["db"]["status"]!="ok"
                or report["telemetry_gaps"] or not report["distribution_observed"]):
            report["status"]="PARTIAL"
    except (Exception,KeyboardInterrupt) as exc:
        report["status"]="FAIL"
        report["error"]=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
        print("FAIL:",report["error"],file=sys.stderr)
    finally:
        (folder/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        summary_file(report,folder)
        print("RESULTADO:",report["status"])
        print("Relatorio:",folder/"report.json")
        print("Resumo:",folder/"summary.md")
        print("Se escala aplicada, replica adicional permanece; nao ha scale-in automatico.")
    if report["status"]!="PASS":
        sys.exit(1 if report["status"]=="FAIL" else 2)

if __name__=="__main__":
    main()
