#!/usr/bin/env python3
"""Small read-only Zabbix Agent 2 checks against Loki and internal health endpoints."""

from __future__ import annotations

import json
import re
import socket
import sys
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

LOKI_URL = "http://loki:3100"
TIMEOUT_SECONDS = 4
LOG_WINDOW_SECONDS = 300

LOG_PATTERNS = {
    "critical": r'(?i)("[ ]?level"?\s*:\s*"(error|fatal|critical)"|\b(error|fatal|panic):|\[(emerg|alert|crit|error)\]|uncaught exception|traceback|segmentation fault|oom-kill)',
    "database": r"(?i)(psycopg.*(error|exception|failed)|sqlstate|deadlock detected|too many connections|database.*(unavailable|error|failure)|connection (refused|reset|timed out)|could not connect|terminating connection|no pg_hba\.conf entry|remaining connection slots are reserved|password authentication failed|role .* does not exist)",
    "http_5xx": r'(?i)("[ ]?status"?\s*:\s*5[0-9]{2}|upstream prematurely closed|connect\(\) failed|upstream timed out|http 5[0-9]{2})',
    "auth_failures": r'(?i)(login_attempt.*failure|authentication failed|invalid credentials)',
    "transaction_failures": r'(?i)(transfer_attempt.*(failed|failure)|payment.*(failed|failure)|idempotency-key reutilizada|saldo insuficiente|conta.*bloqueada)',
    "security_signals": r'(?i)(status"\s*:\s*(403|429)|rate.?limit|too many requests|invalid token|token rejected|jwt_secret_rejected|blocked|forbidden|password authentication failed|role .* does not exist)',
}

HTTP_HEALTH_URLS = {
    "frontend": "http://frontend:3000/health",
    "auth-service": "http://auth-service:3000/health",
    "accounts-api": "http://accounts-api:3000/health",
    "payments-service": "http://payments-service:3000/health",
    "gateway": "http://gateway/gateway-health",
    "gateway-standby": "http://gateway-standby/gateway-health",
    "prometheus": "http://prometheus:9090/-/ready",
    "node-exporter": "http://node-exporter:9100/metrics",
    "cadvisor": "http://cadvisor:8080/",  # Lightweight readiness probe; Prometheus scrapes /metrics.
    "grafana": "http://grafana:3000/api/health",
    "alertmanager": "http://alertmanager:9093/-/healthy",
    "loki": "http://loki:3100/ready",
    "alloy": "http://alloy:12345/-/ready",
    "postgres-exporter": "http://postgres-exporter:9187/metrics",
    "zabbix-web": "http://zabbix-web:8080/",
}


def http_status(url: str) -> int:
    try:
        with urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            return 1 if 200 <= response.status < 300 else 0
    except (OSError, URLError, TimeoutError, ValueError):
        return 0


def tcp_status(host: str, port: int) -> int:
    try:
        with socket.create_connection((host, port), timeout=TIMEOUT_SECONDS):
            return 1
    except OSError:
        return 0


def postgres_status() -> int:
    """Check the PostgreSQL exporter and the actual pg_up value, not only HTTP."""
    try:
        with urlopen(HTTP_HEALTH_URLS["postgres-exporter"], timeout=TIMEOUT_SECONDS) as response:
            body = response.read(2_000_000).decode("utf-8", errors="replace")
        return 1 if re.search(r"(?m)^pg_up(?:\{[^}]*\})?\s+1(?:\.0)?$", body) else 0
    except (OSError, URLError, TimeoutError, ValueError):
        return 0


def loki_ready() -> int:
    return http_status(f"{LOKI_URL}/ready")


def log_count(pattern_name: str) -> int:
    """Return aggregated counts from Loki; never export raw log lines to Zabbix."""
    now = int(time.time())
    if pattern_name == "all":
        query = 'sum(count_over_time({job="containers"}[5m]))'
    else:
        pattern = LOG_PATTERNS.get(pattern_name)
        if pattern is None:
            raise ValueError("unsupported log category")
        # JSON encoding escapes quotes/backslashes for LogQL string literals.
        query = 'sum(count_over_time({job="containers"} |~ ' + json.dumps(pattern) + ' [5m]))'

    params = urlencode({"query": query, "time": str(now)})
    with urlopen(f"{LOKI_URL}/loki/api/v1/query?{params}", timeout=TIMEOUT_SECONDS) as response:
        payload = json.loads(response.read(1_000_000).decode("utf-8"))

    if payload.get("status") != "success":
        raise RuntimeError("Loki returned a non-success status")
    vectors = payload.get("data", {}).get("result", [])
    total = 0
    for vector in vectors:
        value = vector.get("value")
        if isinstance(value, list) and len(value) > 1:
            total += int(float(value[1]))
    return total


def service_health(name: str) -> int:
    """Service names are allow-listed; no host/URL is accepted from item input."""
    if name in HTTP_HEALTH_URLS:
        if name == "postgres-exporter":
            try:
                with urlopen(HTTP_HEALTH_URLS[name], timeout=TIMEOUT_SECONDS) as response:
                    return 1 if 200 <= response.status < 300 else 0
            except (OSError, URLError, TimeoutError, ValueError):
                return 0
        return http_status(HTTP_HEALTH_URLS[name])

    if name == "postgres":
        return postgres_status()
    if name == "zabbix-server":
        return tcp_status("zabbix-server", 10051)
    if name == "zabbix-db":
        return tcp_status("zabbix-db", 3306)
    raise ValueError("unsupported service name")


def main() -> int:
    if len(sys.argv) < 2:
        return 2

    command = sys.argv[1]
    try:
        if command == "loki-health":
            value = loki_ready()
        elif command == "log-count" and len(sys.argv) == 3:
            value = log_count(sys.argv[2])
        elif command == "service-health" and len(sys.argv) == 3:
            value = service_health(sys.argv[2])
        else:
            return 2
    except Exception:
        # Do not log query strings or raw log bodies; a failed check is visible as
        # unsupported data and the separate health item reports Loki availability.
        return 1

    print(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
