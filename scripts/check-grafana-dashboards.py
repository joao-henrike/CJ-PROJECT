#!/usr/bin/env python3
"""Check provisioned dashboards through Grafana's HTTP API.

Set GRAFANA_ADMIN_PASSWORD and optionally GRAFANA_ADMIN_USER / GRAFANA_URL.
No credentials or query strings are printed in output.
"""
import base64
import json
import os
import time
from urllib.request import Request, urlopen

EXPECTED_TITLES = {
    "Banco Aurora — Visao Geral (v0.1)",
    "Banco Aurora — Disponibilidade dos Serviços",
    "Banco Aurora — Transações Bancárias",
    "CJ BANK — Segurança Pós-Quântica",
    "Banco Aurora — Capacidade e Concorrência",
    "CJ BANK — Saúde da Observabilidade",
    "CJ BANK — PostgreSQL do Zabbix",
    "CJ BANK — Nginx e Borda HTTP",
    "CJ BANK — HTTPS e Certificados",
}


def main():
    password = os.environ.get("GRAFANA_ADMIN_PASSWORD")
    if not password:
        raise SystemExit("FAIL: configure GRAFANA_ADMIN_PASSWORD (não é exibida no log)")
    user = os.environ.get("GRAFANA_ADMIN_USER", "admin")
    base_url = os.environ.get("GRAFANA_URL", "http://127.0.0.1:3001").rstrip("/")
    token = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
    last_error = None
    seen = set()
    for attempt in range(30):
        req = Request(base_url + "/api/search?type=dash-db",
                      headers={"Authorization": "Basic " + token, "Accept": "application/json"})
        try:
            with urlopen(req, timeout=5) as response:
                data = json.load(response)
            if not isinstance(data, list):
                raise ValueError("Grafana search returned unexpected data")
            seen = {item.get("title") for item in data if item.get("type") == "dash-db"}
            if EXPECTED_TITLES <= seen:
                print("OK: Grafana API confirms all 9 dashboards were provisioned:")
                for title in sorted(EXPECTED_TITLES):
                    print(" - " + title)
                return
            last_error = "missing dashboards: " + ", ".join(sorted(EXPECTED_TITLES - seen))
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            last_error = str(exc)
        if attempt < 29:
            time.sleep(2)
    raise SystemExit("FAIL: Grafana did not import all dashboards. " + str(last_error))


if __name__ == "__main__":
    main()
