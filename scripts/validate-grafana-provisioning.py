#!/usr/bin/env python3
"""Validate Grafana dashboards loaded by the Docker Compose bind mount.

Only uses Python's standard library so this runs before dependency installation.
Does not contact Grafana. Use check-grafana-dashboards.py for runtime verification.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "monitoring/grafana/provisioning/dashboards/json"
EXPECTED = {
    "overview.json": ("Banco Aurora — Visao Geral (v0.1)", 9),
    "disponibilidade-servicos.json": ("Banco Aurora — Disponibilidade dos Serviços", 10),
    "transacoes-bancarias.json": ("Banco Aurora — Transações Bancárias", 8),
    "pqc-security.json": ("CJ BANK — Segurança Pós-Quântica", 24),
    "capacity.json": ("Banco Aurora — Capacidade e Concorrência", 10),
    "observability-health.json": ("CJ BANK — Saúde da Observabilidade", 24),
    "postgres-zabbix.json": ("CJ BANK — PostgreSQL do Zabbix", 7),
    "nginx-edge.json": ("CJ BANK — Nginx e Borda HTTP", 10),
    "tls-blackbox.json": ("CJ BANK — HTTPS e Certificados", 7),
}


def require(condition, message):
    if not condition:
        raise SystemExit(f"FAIL: {message}")


def check():
    files = {p.name for p in DIRECTORY.glob("*.json")}
    require(files == set(EXPECTED), f"unexpected dashboard files {files ^ set(EXPECTED)}")
    provider = (DIRECTORY.parent / "dashboards.yml").read_text(encoding="utf-8")
    require("path: /etc/grafana/provisioning/dashboards/json" in provider,
            "file provider does not read mounted dashboard directory")
    require(re.search(r"updateIntervalSeconds:\s+([1-9]\d*)", provider),
            "no positive dashboard reload interval")
    compose = (ROOT / "infra/docker-compose.yml").read_text(encoding="utf-8")
    require("../monitoring/grafana/provisioning:/etc/grafana/provisioning:ro" in compose,
            "Grafana provisioning is not mounted into the container")
    datasource_text = (ROOT / "monitoring/grafana/provisioning/datasources/datasources.yml").read_text(encoding="utf-8")
    for name, uid in (("Prometheus", "prometheus"), ("Loki", "loki")):
        require(f"name: {name}" in datasource_text and f"uid: {uid}" in datasource_text,
                f"missing configured datasource {name}/{uid}")
    seen_ids, seen_titles = set(), set()
    expected_query_types = {"prometheus", "loki"}
    for filename, (title, panel_count) in EXPECTED.items():
        dashboard = json.loads((DIRECTORY / filename).read_text(encoding="utf-8"))
        if filename in ("overview.json", "pqc-security.json", "capacity.json", "observability-health.json", "postgres-zabbix.json", "nginx-edge.json", "tls-blackbox.json"):
            require("apiVersion" not in dashboard, "overview should remain classic")
            require(dashboard.get("id") is None, "overview database id must be null")
            uid = dashboard["uid"]
            panels = dashboard["panels"]
            queries = [t for p in panels for t in p.get("targets", [])]
            for p in panels:
                if filename == "pqc-security.json" and p.get("type") == "text":
                    require(p.get("options", {}).get("mode") == "markdown"
                            and bool(p["options"].get("content"))
                            and not p.get("targets"), "invalid PQC contextual panel")
                    continue
                require(p.get("datasource", {}).get("uid") in {"prometheus", "loki"},
                        f"overview datasource UID invalid: {p.get('title')}")
        else:
            require(dashboard.get("apiVersion") == "dashboard.grafana.app/v2" and dashboard.get("kind") == "Dashboard",
                    f"{filename}: unexpected format (expected Grafana 13 V2 resource)")
            require(set(dashboard["metadata"]) == {"name"},
                    f"{filename}: exported server metadata must not be versioned")
            uid = dashboard["metadata"]["name"]
            elements = dashboard["spec"]["elements"]
            panels = [v for v in elements.values() if v.get("kind") == "Panel"]
            require(len(panels) == len(elements), f"{filename}: unsupported dashboard elements")
            items = dashboard["spec"]["layout"]["spec"]["items"]
            require(len(items) == len(panels), f"{filename}: grid references mismatch")
            require({x["spec"]["element"]["name"] for x in items} == set(elements),
                    f"{filename}: missing or extra grid references")
            queries = [q for p in panels for q in p["spec"]["data"]["spec"]["queries"]]
            for p in panels:
                s = p["spec"]
                require(s["vizConfig"]["group"] in {"stat", "timeseries", "logs"},
                        f"{filename}: unsupported panel type")
                require("fieldConfig" in s["vizConfig"]["spec"] and "options" in s["vizConfig"]["spec"],
                        f"{filename}: incomplete visual configuration")
            for q in queries:
                definition = q["spec"]["query"]
                group = definition["group"]
                require(group in expected_query_types, f"{filename}: unexpected datasource type {group}")
                expected_name = "Prometheus" if group == "prometheus" else "Loki"
                require(definition["datasource"]["name"] == expected_name,
                        f"{filename}: datasource must match the provisioned name {expected_name}")
                require(definition["spec"].get("expr"), f"{filename}: query without expression")
        actual_title = dashboard.get("title") if filename in ("overview.json", "pqc-security.json", "capacity.json", "observability-health.json", "postgres-zabbix.json", "nginx-edge.json", "tls-blackbox.json") else dashboard["spec"]["title"]
        require(actual_title == title, f"{filename}: unexpected dashboard title {actual_title}")
        require(len(panels) == panel_count, f"{filename}: expected {panel_count} panels, got {len(panels)}")
        require(uid not in seen_ids and actual_title not in seen_titles,
                f"{filename}: duplicate UID or title")
        seen_ids.add(uid)
        seen_titles.add(actual_title)
        print(f"OK: {filename}: {panel_count} panels, {len(queries)} queries, uid={uid}")
    require(sum(EXPECTED[n][1] for n in EXPECTED) == 109, "expected 109 provisioned panels")
    print("OK: 9 dashboards, 109 panels, automatic provisioning mount and datasource names validated")


if __name__ == "__main__":
    check()
