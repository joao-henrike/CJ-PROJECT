#!/usr/bin/env python3
"""Conservative host-side CJBank scale-out controller; dry-run by default."""
import argparse
import fcntl
import json
import math
import os
import pathlib
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
SERVICES = ("frontend", "auth-service", "accounts-api", "payments-service")
DB_SERVICES = ("auth-service", "accounts-api")
PROM = "http://127.0.0.1:9090"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
METRICS_DIR = ROOT / "infra/.autoscaler-metrics"
METRIC_NAMES = {
    "cycle_timestamp_seconds", "cycle_success", "dry_run",
    "running_replicas", "healthy_replicas", "scraped_replicas",
    "recommended_replicas", "maximum_replicas", "rps",
    "rps_per_replica", "rps_threshold", "saturation", "db_budget_ok",
    "evaluation_valid", "decision_scale_out", "host_available_memory_bytes",
    "db_reserved_connections", "db_max_connections", "db_reserve_connections",
}


def record(metrics, name, value, service=None):
    if name not in METRIC_NAMES or (service is not None and service not in SERVICES):
        raise ValueError("unknown metric or service")
    if not math.isfinite(value):
        raise ValueError("nonfinite metric")
    metrics[(name, service)] = float(value)


def render_metrics(metrics):
    lines = []
    for name in sorted({key[0] for key in metrics}):
        lines.append(f"# TYPE cjbank_autoscaler_{name} gauge")
        for (metric, service), value in sorted(metrics.items(), key=lambda row: (row[0][0], row[0][1] or "")):
            if metric == name:
                label = f'{{service="{service}"}}' if service is not None else ""
                lines.append(f"cjbank_autoscaler_{name}{label} {value:.17g}")
    return "\n".join(lines) + "\n"


def publish_metrics(metrics, directory=METRICS_DIR):
    # Atomic rename: node_exporter never reads a partially written .prom file.
    if directory.is_symlink() or not directory.is_dir():
        raise RuntimeError("create the dedicated textfile directory first")
    fd, temporary = tempfile.mkstemp(prefix=".autoscaler-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(render_metrics(metrics))
            stream.flush()
            os.fchmod(stream.fileno(), 0o644)
            os.fsync(stream.fileno())
        os.replace(temporary, directory / "autoscaler.prom")
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)



def log(event, **fields):
    print(json.dumps({"event": event, **fields}, ensure_ascii=False), flush=True)


def parse_rows(raw):
    raw = raw.strip()
    if not raw:
        return []
    return json.loads(raw) if raw.startswith("[") else [json.loads(x) for x in raw.splitlines()]


def choose_scale(*, running, healthy, scraped, rps, saturation, maximum, threshold, db_budget_ok):
    """No assumptions if metrics are absent; never scale in automatically."""
    if (running < 1 or running != healthy or running != scraped
            or not math.isfinite(rps) or not math.isfinite(saturation)
            or rps < 0 or saturation < 0):
        return False
    return (running < maximum and db_budget_ok
            and (rps / running > threshold or saturation >= 0.8))


def query(expr):
    url = PROM + "/api/v1/query?" + urllib.parse.urlencode({"query": expr})
    with OPENER.open(url, timeout=4) as response:
        result = json.load(response)
    if result.get("status") != "success":
        raise RuntimeError("prometheus query failed")
    values = result["data"]["result"]
    if len(values) != 1:
        raise RuntimeError("metric missing or ambiguous")
    value = float(values[0]["value"][1])
    if not math.isfinite(value):
        raise RuntimeError("nonfinite metric")
    return value


def workload_rps(service, running):
    selector = '{job="' + service + '"}'
    counter = 'bank_http_workload_requests_total' + selector
    healthy = '(up' + selector + ' == 1)'
    rates = 'rate(' + counter + '[2m]) and on(job,instance) ' + healthy
    # Every healthy replica must expose a fresh counter and enough samples for rate().
    fresh = '((time() - timestamp(' + counter + ')) <= 45) and on(job,instance) ' + healthy
    if query('count(' + fresh + ')') != running or query('count(' + rates + ')') != running:
        raise RuntimeError("workload counter incomplete")
    return query('sum(' + rates + ')')


def backend_saturation(service, running):
    selector = '{job="' + service + '"}'
    healthy = '(up' + selector + ' == 1)'
    ratio = '(bank_http_inflight_requests' + selector + ' / bank_http_inflight_capacity' + selector + ')'
    valid = '(' + ratio + ' >= 0) and on(job,instance) ' + healthy
    if query('count(' + valid + ')') != running:
        raise RuntimeError("admission metrics incomplete")
    return query('max(' + valid + ')')


class Controller:
    def __init__(self, mode, sudo, maximum, threshold, reserve, service=None):
        self.metrics = {}
        self.service = service
        self.mode = mode
        self.maximum = maximum
        self.threshold = threshold
        self.reserve = reserve
        self.docker = ["sudo", "-n", "docker"] if sudo else ["docker"]
        self.compose = self.docker + ["compose", "--profile", "https", "--env-file", "infra/.env",
            "-f", "infra/docker-compose.yml", "-f", "infra/docker-compose.https.yml",
            "-f", "infra/docker-compose.security.yml"]
        if mode == "pqc":
            self.compose += ["-f", "infra/docker-compose.pqc.yml"]

    def run(self, args, *, timeout=25):
        result = subprocess.run(args, cwd=ROOT, check=True, text=True,
                                capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout)
        return result.stdout

    def dc(self, *args, timeout=25):
        return self.run(self.compose + list(args), timeout=timeout)

    def cycle(self, apply):
        self.metrics = {}
        record(self.metrics, 'dry_run', not apply)
        cfg = json.loads(self.dc("config", "--format", "json"))
        project = cfg["name"]
        rows = parse_rows(self.dc("ps", "--all", "--format", "json"))
        if any(r.get("Service") == "autoscaler" and r.get("State") == "running" for r in rows):
            raise RuntimeError("legacy autoscaler active; stop it before using this controller")
        edges = [r for r in rows if r.get("Service") == "tls-edge" and r.get("State") == "running"]
        if len(edges) != 1:
            raise RuntimeError("expected exactly one running TLS edge")
        mounts = json.loads(self.run(self.docker + ["inspect", "--format", "{{json .Mounts}}", edges[0]["ID"]]))
        expected = "nginx.pqc.conf" if self.mode == "pqc" else "nginx.conf"
        if not any(m["Destination"] == "/etc/nginx/nginx.conf"
                   and pathlib.Path(m["Source"]).name == expected for m in mounts):
            raise RuntimeError("current TLS mode does not match requested mode")

        counts = {}
        for service in SERVICES:
            group = [r for r in rows if r.get("Service") == service]
            running = sum(r.get("State") == "running" for r in group)
            healthy = sum(r.get("State") == "running" and r.get("Health") == "healthy" for r in group)
            counts[service] = (running, healthy, len(group))
            record(self.metrics, 'running_replicas', running, service)
            record(self.metrics, 'healthy_replicas', healthy, service)
            record(self.metrics, 'maximum_replicas', self.maximum, service)
            record(self.metrics, 'rps_threshold', self.threshold, service)
            record(self.metrics, 'evaluation_valid', 0, service)
        pools = {s: int(cfg["services"][s]["environment"]["DB_POOL_MAX_SIZE"]) for s in DB_SERVICES}
        capacity = int(self.dc("exec", "-T", "db", "sh", "-ec",
            'export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"; exec mariadb --protocol=socket -uroot -N -e "SELECT @@max_connections"').strip())
        # Include declared desired count and stopped replicas in worst-case budget.
        committed = sum(max(counts[s][2], int(cfg["services"][s].get("deploy", {}).get("replicas", 1)))
                        * pools[s] for s in DB_SERVICES)
        available_kib = next(int(x.split()[1]) for x in pathlib.Path("/proc/meminfo").read_text().splitlines()
                             if x.startswith("MemAvailable:"))
        log("capacity", project=project, mode=self.mode, dry_run=not apply,
            reserved_db_connections=committed, db_max_connections=capacity,
            free_memory_mib=available_kib // 1024)
        record(self.metrics, 'host_available_memory_bytes', available_kib * 1024)
        record(self.metrics, 'db_reserved_connections', committed)
        record(self.metrics, 'db_max_connections', capacity)
        record(self.metrics, 'db_reserve_connections', self.reserve)
        if available_kib < 1024 * 1024:
            log("skip", reason="less than 1 GiB host memory available")
            return
        for service in ((self.service,) if self.service else SERVICES):
            running, healthy, total = counts[service]
            if total != running:
                log("skip", service=service, reason="stopped or restarting replica")
                continue
            stage = "discovery"
            try:
                scraped = query('count(up{job="' + service + '"} == 1)')
                all_targets = query('count(up{job="' + service + '"})')
                age = query('max(time() - timestamp(up{job="' + service + '"}))')
                record(self.metrics, 'scraped_replicas', scraped, service)
                if scraped != all_targets or age > 45 or age < 0 or scraped != running or healthy != running or running < 2:
                    raise RuntimeError("stale/unhealthy discovery")
                stage = "workload_rps"
                rps = workload_rps(service, running)
                stage = "admission_saturation"
                saturation = 0.0 if service == "frontend" else backend_saturation(service, running)
            except (OSError, ValueError, KeyError, RuntimeError) as exc:
                log("skip", service=service, reason="metrics unavailable or incomplete",
                    stage=stage, error_type=type(exc).__name__)
                continue
            if rps < 0 or saturation < 0:
                log("skip", service=service, reason="invalid negative metric")
                continue
            desired = running + 1
            db_ok = committed + pools.get(service, 0) + self.reserve <= capacity
            scale = choose_scale(running=running, healthy=healthy, scraped=scraped,
                                 rps=rps, saturation=saturation, maximum=self.maximum,
                                 threshold=self.threshold, db_budget_ok=db_ok)
            record(self.metrics, 'rps', rps, service)
            record(self.metrics, 'rps_per_replica', rps / running, service)
            # Frontend has no admission saturation instrument; do not publish a synthetic zero.
            if service != "frontend":
                record(self.metrics, 'saturation', saturation, service)
            record(self.metrics, 'db_budget_ok', db_ok, service)
            record(self.metrics, 'evaluation_valid', 1, service)
            record(self.metrics, 'decision_scale_out', scale, service)
            record(self.metrics, 'recommended_replicas', desired if scale else running, service)
            if not scale:
                log("hold", service=service, replicas=running, rps=round(rps, 2))
                continue
            log("scale_out", service=service, from_replicas=running, to_replicas=desired,
                rps=round(rps, 2), saturation=round(saturation, 3), dry_run=not apply)
            if apply:
                # No rebuild, no dependency recreation, no volume changes.
                self.dc("up", "-d", "--no-deps", "--no-build", "--no-recreate",
                        "--scale", f"{service}={desired}", service, timeout=90)
                # At most one actual change per cycle, then wait for discovery/health.
                return
            # Dry-run evaluates all services without applying any change.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("https", "pqc"), required=True)
    parser.add_argument("--apply", action="store_true", help="actually add replica; default is simulation")
    parser.add_argument("--metrics", action="store_true", help="publish actual evaluation snapshot to Node Exporter textfile collector")
    parser.add_argument("--watch", action="store_true", help="run in foreground every 90 seconds")
    parser.add_argument("--sudo", action="store_true", help="use sudo -n docker; authenticate first")
    parser.add_argument("--max-replicas", type=int, choices=range(2, 7), default=4)
    parser.add_argument("--rps-per-replica", type=float, default=20.0)
    parser.add_argument("--db-reserve", type=int, default=20)
    parser.add_argument("--service", choices=SERVICES, help="optional single candidate; all dependency budgets still checked")
    args = parser.parse_args()
    if not math.isfinite(args.rps_per_replica) or args.rps_per_replica <= 0 or args.db_reserve < 10:
        parser.error("threshold must be positive and reserve at least 10")
    ctl = Controller(args.mode, args.sudo, args.max_replicas, args.rps_per_replica, args.db_reserve, args.service)
    # Lock per user and clone; run only one controller per Compose project.
    lock_path = pathlib.Path(tempfile.gettempdir()) / f"cjbank-scale-{os.getuid()}.lock"
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("controller already running") from None
        while True:
            success = False
            try:
                ctl.cycle(args.apply)
                success = True
            except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
                # Do not print docker config, environment, command arguments or stderr.
                log("cycle_error", reason=type(exc).__name__)
            if args.metrics:
                try:
                    record(ctl.metrics, "cycle_success", success)
                    record(ctl.metrics, "cycle_timestamp_seconds", time.time())
                    publish_metrics(ctl.metrics)
                    log("metrics_published", success=success, dry_run=not args.apply)
                except (OSError, ValueError, RuntimeError) as exc:
                    log("metrics_error", reason=type(exc).__name__)
                    success = False
            if not args.watch:
                if not success:
                    raise SystemExit(1) from None
                break
            time.sleep(90)


if __name__ == "__main__":
    main()
