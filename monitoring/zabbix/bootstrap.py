#!/usr/bin/env python3
"""Idempotent, first-party Zabbix provisioning for Banco Aurora (stdlib only)."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API_URL = os.environ["ZABBIX_API_URL"]
ADMIN_PASSWORD = os.environ["ZABBIX_ADMIN_PASSWORD"]
GRAFANA_PASSWORD = os.environ["ZABBIX_GRAFANA_PASSWORD"]
MARIADB_PASSWORD = os.environ["ZABBIX_MARIADB_MONITOR_PASSWORD"]
TEMPLATE_PATH = Path("/bootstrap/template.yaml")
HOST_NAME = "bank-db-mariadb"
HOST_VISIBLE_NAME = "Banco Aurora - MariaDB"
TEMPLATE_NAME = "MySQL by Zabbix agent 2"
HOST_GROUP_NAME = "Hosts/Bank Aurora"
TEMPLATE_GROUP_NAME = "Templates/Databases"
GRAFANA_GROUP_NAME = "Grafana read-only"
GRAFANA_USER_NAME = "grafana_reader"


class ZabbixAPI:
    def __init__(self, url: str) -> None:
        self.url = url
        self.request_id = 0
        self.token: str | None = None

    def call(self, method: str, params: Any = None, *, authenticated: bool = True) -> Any:
        self.request_id += 1
        body = {
            "jsonrpc": "2.0",
            "method": method,
            "params": [] if params is None else params,
            "id": self.request_id,
        }
        headers = {"Content-Type": "application/json-rpc"}
        if authenticated and self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(
            self.url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Zabbix API transport failed for {method}: {exc}") from exc
        if "error" in payload:
            error = payload["error"]
            detail = str(error.get("data", "")).replace("\n", " ")
            raise RuntimeError(
                f"Zabbix API {method} failed: {error.get('message', 'unknown error')} {detail}"
            )
        return payload.get("result")

    def login(self, username: str, password: str) -> str:
        token = self.call(
            "user.login",
            {"username": username, "password": password},
            authenticated=False,
        )
        if not isinstance(token, str) or not token:
            raise RuntimeError("Zabbix API returned an empty authentication token")
        self.token = token
        return token


def first(result: list[dict[str, Any]]) -> dict[str, Any] | None:
    return result[0] if result else None


def wait_for_api(api: ZabbixAPI) -> None:
    for attempt in range(1, 121):
        try:
            version = api.call("apiinfo.version", [], authenticated=False)
            print(f"Zabbix API is ready (version {version})", flush=True)
            return
        except Exception as exc:
            if attempt % 10 == 0:
                print(f"Waiting for Zabbix API ({attempt}/120): {exc}", flush=True)
            time.sleep(2)
    raise RuntimeError("Zabbix API did not become ready within 240 seconds")


def authenticate_admin(api: ZabbixAPI) -> None:
    last_error: Exception | None = None
    accepted_password: str | None = None
    candidates = dict.fromkeys([ADMIN_PASSWORD, "zabbix"])

    # The web UI can become healthy a little before the server finishes
    # initializing its PostgreSQL schema. Retry login to avoid a startup race.
    for attempt in range(1, 61):
        for candidate in candidates:
            try:
                api.login("Admin", candidate)
                accepted_password = candidate
                break
            except RuntimeError as exc:
                last_error = exc
        if accepted_password is not None:
            break
        if attempt % 10 == 0:
            print(
                f"Waiting for Zabbix Admin API login ({attempt}/60): {last_error}",
                flush=True,
            )
        time.sleep(2)

    if accepted_password is None:
        raise RuntimeError(
            "Could not authenticate the Zabbix Admin user with the configured password "
            "or the first-run default. Check ZABBIX_ADMIN_PASSWORD and existing Zabbix volume."
        ) from last_error

    if accepted_password != ADMIN_PASSWORD:
        admin = first(
            api.call("user.get", {"output": ["userid"], "filter": {"username": ["Admin"]}})
        )
        if not admin:
            raise RuntimeError("Zabbix Admin account was not found")
        api.call(
            "user.update",
            {
                "userid": admin["userid"],
                "passwd": ADMIN_PASSWORD,
                "current_passwd": accepted_password,
            },
        )
        api.login("Admin", ADMIN_PASSWORD)
        print("Rotated the initial Zabbix Admin password", flush=True)


def ensure_template(api: ZabbixAPI) -> dict[str, Any]:
    source = TEMPLATE_PATH.read_text(encoding="utf-8")
    rules = {
        "template_groups": {"createMissing": True, "updateExisting": True},
        "templates": {"createMissing": True, "updateExisting": True},
        "items": {"createMissing": True, "updateExisting": True},
        "discoveryRules": {"createMissing": True, "updateExisting": True},
        "triggers": {"createMissing": True, "updateExisting": True},
        "graphs": {"createMissing": True, "updateExisting": True},
        "valueMaps": {"createMissing": True, "updateExisting": True},
        "templateDashboards": {"createMissing": False, "updateExisting": False},
    }
    api.call(
        "configuration.import",
        {"format": "yaml", "source": source, "rules": rules},
    )
    template = first(api.call(
        "template.get",
        {
            "output": ["templateid", "host", "name"],
            "filter": {"host": [TEMPLATE_NAME]},
        },
    ))
    if not template:
        raise RuntimeError(f"Imported template was not found: {TEMPLATE_NAME}")
    print(f"Imported/updated official template: {TEMPLATE_NAME}", flush=True)
    return template


def ensure_host_group(api: ZabbixAPI) -> str:
    group = first(api.call(
        "hostgroup.get",
        {"output": ["groupid", "name"], "filter": {"name": [HOST_GROUP_NAME]}},
    ))
    if group:
        return str(group["groupid"])
    result = api.call("hostgroup.create", {"name": HOST_GROUP_NAME})
    return str(result["groupids"][0])


def ensure_template_group(api: ZabbixAPI) -> str:
    group = first(api.call(
        "templategroup.get",
        {"output": ["groupid", "name"], "filter": {"name": [TEMPLATE_GROUP_NAME]}},
    ))
    if not group:
        raise RuntimeError(f"Template group was not found after import: {TEMPLATE_GROUP_NAME}")
    return str(group["groupid"])


def ensure_grafana_user(api: ZabbixAPI, host_group_id: str, template_group_id: str) -> None:
    groups = api.call(
        "usergroup.get",
        {"output": ["usrgrpid", "name"], "filter": {"name": [GRAFANA_GROUP_NAME]}},
    )
    rights = {
        "name": GRAFANA_GROUP_NAME,
        "hostgroup_rights": [{"id": host_group_id, "permission": 2}],
        "templategroup_rights": [{"id": template_group_id, "permission": 2}],
    }
    group = first(groups)
    if group:
        group_id = str(group["usrgrpid"])
        api.call("usergroup.update", {"usrgrpid": group_id, **rights})
    else:
        group_result = api.call("usergroup.create", rights)
        group_id = str(group_result["usrgrpids"][0])

    roles = api.call("role.get", {"output": ["roleid", "name", "type"]})
    user_role = next(
        (
            item for item in roles
            if item.get("name") == "User role" and str(item.get("type")) == "1"
        ),
        None,
    )
    if not user_role:
        user_role = next(
            (
                item for item in roles
                if str(item.get("type")) == "1" and "guest" not in item.get("name", "").lower()
            ),
            None,
        )
    if not user_role:
        raise RuntimeError("A read-only Zabbix user role (type User) was not found")

    existing_user = first(api.call(
        "user.get",
        {"output": ["userid", "username"], "filter": {"username": [GRAFANA_USER_NAME]}},
    ))
    user_fields = {
        "username": GRAFANA_USER_NAME,
        "name": "Grafana",
        "surname": "Reader",
        "passwd": GRAFANA_PASSWORD,
        "roleid": str(user_role["roleid"]),
        "usrgrps": [{"usrgrpid": group_id}],
    }
    if existing_user:
        api.call("user.update", {"userid": existing_user["userid"], **user_fields})
    else:
        api.call("user.create", user_fields)
    print("Provisioned the least-privilege grafana_reader account", flush=True)


def ensure_monitored_host(
    api: ZabbixAPI, template: dict[str, Any], host_group_id: str
) -> None:
    template_id = str(template["templateid"])
    macros = [
        {"macro": "{$MYSQL.DSN}", "value": "tcp://db:3306"},
        {"macro": "{$MYSQL.USER}", "value": "zbx_monitor"},
        {"macro": "{$MYSQL.PASSWORD}", "value": MARIADB_PASSWORD, "type": 1},
    ]
    interfaces = [{
        "type": 1,
        "main": 1,
        "useip": 0,
        "ip": "",
        "dns": "zabbix-agent2",
        "port": "10050",
    }]
    existing = first(api.call(
        "host.get",
        {
            "output": ["hostid", "host", "name"],
            "filter": {"host": [HOST_NAME]},
            "selectInterfaces": "extend",
        },
    ))
    if existing:
        api.call(
            "host.update",
            {
                "hostid": existing["hostid"],
                "name": HOST_VISIBLE_NAME,
                "status": 0,
                "groups": [{"groupid": host_group_id}],
                # Interfaces are immutable through host.update if they are bound
                # to existing items. Preserve interfaces on an existing host.
                # Use hostinterface.update in a separately approved migration.
                "templates": [{"templateid": template_id}],
                "macros": macros,
            },
        )
        print(f"Updated monitored host: {HOST_NAME}", flush=True)
    else:
        api.call(
            "host.create",
            {
                "host": HOST_NAME,
                "name": HOST_VISIBLE_NAME,
                "status": 0,
                "groups": [{"groupid": host_group_id}],
                "interfaces": interfaces,
                "templates": [{"templateid": template_id}],
                "macros": macros,
            },
        )
        print(f"Created monitored host: {HOST_NAME}", flush=True)


def main() -> None:
    api = ZabbixAPI(API_URL)
    wait_for_api(api)
    authenticate_admin(api)
    template = ensure_template(api)
    host_group_id = ensure_host_group(api)
    template_group_id = ensure_template_group(api)
    ensure_monitored_host(api, template, host_group_id)
    ensure_grafana_user(api, host_group_id, template_group_id)
    print(
        "Zabbix bootstrap completed: MariaDB template/host and Grafana read-only user are ready.",
        flush=True,
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Zabbix bootstrap failed: {exc}", flush=True)
        raise
