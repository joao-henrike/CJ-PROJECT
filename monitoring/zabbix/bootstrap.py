#!/usr/bin/env python3
"""Idempotently create the Zabbix host, active items and triggers for Banco Aurora."""

from __future__ import annotations

import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API_URL = os.getenv("ZABBIX_API_URL", "http://zabbix-web:8080/api_jsonrpc.php")
ADMIN_PASSWORD = os.environ.get("ZABBIX_ADMIN_PASSWORD", "")
HOST = "Banco-Aurora-Logs"
HOST_VISIBLE_NAME = "Banco Aurora - logs e disponibilidade"
HOST_GROUP = "Banco Aurora"

SERVICES = [
    ("frontend", "Frontend"),
    ("auth-service", "Autenticação"),
    ("accounts-api", "Contas, transferências e Pix"),
    ("payments-service", "Pagamentos"),
    ("gateway", "API Gateway principal"),
    ("gateway-standby", "API Gateway standby"),
    ("postgres", "PostgreSQL transacional"),
    ("postgres-exporter", "PostgreSQL exporter"),
    ("prometheus", "Prometheus"),
    ("node-exporter", "Node exporter"),
    ("cadvisor", "cAdvisor"),
    ("grafana", "Grafana"),
    ("alertmanager", "Alertmanager"),
    ("loki", "Loki"),
    ("alloy", "Grafana Alloy"),
    ("zabbix-server", "Zabbix server"),
    ("zabbix-db", "Banco de dados do Zabbix"),
    ("zabbix-web", "Interface web do Zabbix"),
]

LOG_ITEMS = [
    ("bank.loki.health", "Loki pronto para consultas", 60),
    ("bank.logs.ingested.count", "Entradas de log recebidas pelo Loki (últimos 5 min)", 60),
    ("bank.logs.critical.count", "Erros críticos nos logs (últimos 5 min)", 60),
    ("bank.logs.database.count", "Erros de banco/conexão nos logs (últimos 5 min)", 60),
    ("bank.logs.http_5xx.count", "Respostas HTTP 5xx nos logs (últimos 5 min)", 60),
    ("bank.logs.auth_failures.count", "Falhas de autenticação nos logs (últimos 5 min)", 60),
    ("bank.logs.transaction_failures.count", "Falhas transacionais nos logs (últimos 5 min)", 60),
    ("bank.logs.security_signals.count", "Sinais de segurança nos logs (últimos 5 min)", 60),
]

TRIGGERS = [
    (
        "Nenhum log recebido pelo Loki nos últimos 5 minutos",
        "last(/Banco-Aurora-Logs/bank.logs.ingested.count)<1",
        3,
    ),
    (
        "Loki indisponível para consulta de logs",
        "last(/Banco-Aurora-Logs/bank.loki.health)=0",
        4,
    ),
    (
        "Erro crítico identificado nos logs da stack",
        "last(/Banco-Aurora-Logs/bank.logs.critical.count)>0",
        3,
    ),
    (
        "Falha de banco de dados identificada nos logs",
        "last(/Banco-Aurora-Logs/bank.logs.database.count)>0",
        4,
    ),
    (
        "Resposta HTTP 5xx identificada nos logs",
        "last(/Banco-Aurora-Logs/bank.logs.http_5xx.count)>0",
        3,
    ),
    (
        "Volume elevado de falhas de autenticação (mais de 20 em 5 min)",
        "last(/Banco-Aurora-Logs/bank.logs.auth_failures.count)>20",
        2,
    ),
    (
        "Falhas transacionais excessivas (mais de 20 em 5 min)",
        "last(/Banco-Aurora-Logs/bank.logs.transaction_failures.count)>20",
        2,
    ),
    (
        "Sinais de segurança elevados (mais de 10 em 5 min)",
        "last(/Banco-Aurora-Logs/bank.logs.security_signals.count)>10",
        3,
    ),
    (
        "Zabbix Agent 2 deixou de enviar dados",
        "nodata(/Banco-Aurora-Logs/agent.ping,5m)=1",
        4,
    ),
]


def api(method: str, params: object, token: str | None = None) -> object:
    body = json.dumps(
        {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
    ).encode("utf-8")
    headers = {"Content-Type": "application/json-rpc"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(API_URL, data=body, headers=headers, method="POST")
    try:
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read(2_000_000).decode("utf-8"))
    except HTTPError as exc:
        try:
            detail = exc.read(2048).decode("utf-8", errors="replace").replace("\\n", " ")
        except OSError:
            detail = ""
        raise RuntimeError(
            f"Zabbix API HTTP {exc.code} ({method}); response={detail[:500]}"
        ) from exc
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            f"Zabbix API not ready or unreachable ({method}): "
            f"{type(exc).__name__}: {exc}"
        ) from exc
    if "error" in payload:
        error = payload["error"]
        message = error.get("data") or error.get("message") or "API request rejected"
        raise RuntimeError(f"Zabbix API {method} failed: {message}")
    return payload["result"]


def wait_for_api() -> None:
    max_wait_seconds = max(15, int(os.getenv("ZABBIX_API_MAX_WAIT_SECONDS", "600")))
    retry_interval_seconds = max(1, int(os.getenv("ZABBIX_API_RETRY_INTERVAL_SECONDS", "5")))
    deadline = time.monotonic() + max_wait_seconds
    attempts = 0
    last_error = "no request attempted"
    while time.monotonic() < deadline:
        attempts += 1
        try:
            version = api("apiinfo.version", {})
            print(f"Zabbix API ready: version={version}; attempts={attempts}", flush=True)
            return
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempts == 1 or attempts % 12 == 0:
                print(
                    f"Waiting for Zabbix API: attempt={attempts}; last_error={last_error}",
                    file=sys.stderr,
                    flush=True,
                )
            time.sleep(retry_interval_seconds)
    raise RuntimeError(
        f"Zabbix API did not become ready within {max_wait_seconds}s "
        f"after {attempts} attempts; last_error={last_error}"
    )


def login(password: str) -> str:
    result = api("user.login", {"username": "Admin", "password": password})
    if not isinstance(result, str):
        raise RuntimeError("Zabbix API returned an invalid login token")
    return result


def authenticate_and_rotate_default_password() -> str:
    if len(ADMIN_PASSWORD) < 24 or ADMIN_PASSWORD.lower() == "zabbix":
        raise RuntimeError("ZABBIX_ADMIN_PASSWORD must be a unique secret of at least 24 characters")
    try:
        return login(ADMIN_PASSWORD)
    except RuntimeError:
        pass

    # Fresh Zabbix databases use Admin/zabbix. Rotate it on the first startup,
    # then authenticate with the configured secret on subsequent runs.
    token = login("zabbix")
    users = api(
        "user.get",
        {"output": ["userid", "username"], "filter": {"username": ["Admin"]}},
        token,
    )
    if not users:
        raise RuntimeError("Default Zabbix Admin user was not found")
    api("user.update", {"userid": users[0]["userid"], "passwd": ADMIN_PASSWORD, "current_passwd": "zabbix"}, token)
    return login(ADMIN_PASSWORD)


def ensure_host_group(token: str) -> str:
    groups = api("hostgroup.get", {"output": ["groupid", "name"], "filter": {"name": [HOST_GROUP]}}, token)
    if groups:
        return groups[0]["groupid"]
    result = api("hostgroup.create", {"name": HOST_GROUP}, token)
    return result["groupids"][0]


def ensure_host(token: str, group_id: str) -> str:
    hosts = api("host.get", {"output": ["hostid", "host"], "filter": {"host": [HOST]}}, token)
    if hosts:
        return hosts[0]["hostid"]
    result = api(
        "host.create",
        {
            "host": HOST,
            "name": HOST_VISIBLE_NAME,
            "groups": [{"groupid": group_id}],
            "status": 0,
        },
        token,
    )
    return result["hostids"][0]


def ensure_item(token: str, host_id: str, key: str, name: str, delay: int = 60) -> None:
    current = api(
        "item.get",
        {"output": ["itemid", "key_"], "hostids": [host_id], "filter": {"key_": [key]}},
        token,
    )
    if current:
        return
    api(
        "item.create",
        {
            "name": name,
            "key_": key,
            "hostid": host_id,
            "type": 7,  # Zabbix agent (active)
            "value_type": 3,  # Numeric unsigned
            "delay": f"{delay}s",
            "history": "7d",
            "trends": "0",
            "status": 0,
        },
        token,
    )


def ensure_trigger(token: str, description: str, expression: str, priority: int) -> None:
    current = api(
        "trigger.get",
        {"output": ["triggerid", "description"], "filter": {"description": [description]}},
        token,
    )
    if current:
        return
    api(
        "trigger.create",
        {
            "description": description,
            "expression": expression,
            "priority": priority,
            "status": 0,
            "comments": "Regra inicial do monitoramento do laboratório Banco Aurora.",
        },
        token,
    )


def main() -> int:
    wait_for_api()
    token = authenticate_and_rotate_default_password()
    group_id = ensure_host_group(token)
    host_id = ensure_host(token, group_id)

    ensure_item(token, host_id, "agent.ping", "Zabbix Agent 2 ativo", 60)
    ensure_item(token, host_id, "bank.loki.health", "Loki pronto para consultas", 60)
    for key, name, delay in LOG_ITEMS[1:]:
        ensure_item(token, host_id, key, name, delay)

    health_keys = {}
    for service, label in SERVICES:
        key = f"bank.service.health[{service}]"
        health_keys[service] = key
        ensure_item(token, host_id, key, f"Disponibilidade: {label}", 60)

    for service, label in SERVICES:
        priority = 4 if service in {
            "auth-service", "accounts-api", "payments-service", "postgres", "gateway"
        } else 3
        key = health_keys[service]
        ensure_trigger(
            token,
            f"Banco Aurora: serviço indisponível — {label}",
            f"last(/{HOST}/{key})=0",
            priority,
        )

    for description, expression, priority in TRIGGERS:
        ensure_trigger(token, description, expression, priority)

    print(f"Zabbix provisionado: host={HOST}; serviços monitorados={len(SERVICES)}; regras={len(SERVICES) + len(TRIGGERS)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Zabbix bootstrap failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
