#!/usr/bin/env python3
"""Read-only recovery inventory. No credential values, raw inspect, or backup payloads."""
import json
import re
import sys

POLICY = {
    "mariadb_data": ("DATABASE", "logical dump + separate roles/grants recovery"),
    "zabbix_db_data": ("DATABASE", "logical dump + separate global roles/grants recovery"),
    "prometheus_data": ("HISTORY", "native TSDB snapshot or consistent stopped-volume backup"),
    "grafana_data": ("STATE", "consistent SQLite backup or stopped-volume archive; provisioning in Git"),
    "loki_data": ("HISTORY", "consistent stopped-volume backup; chunks/index/WAL/compactor"),
    "zabbix_snmptraps": ("STATE", "consistent stopped-volume archive; retain pending traps"),
    "zabbix_export": ("HISTORY", "consistent stopped-volume archive; exported data"),
    "alertmanager_data": ("STATE", "consistent stopped-volume archive; silences and notification state"),
    "alloy_data": ("STATE", "consistent stopped-volume backup; positions and replay implications"),
    "mobile_node_modules": ("REBUILD", "recreate from image and lockfile; no data backup required"),
    "mitre_audit_events": ("AUDIT", "consistent archive while writer is stopped"),
    "mitre_webhook_secret": ("PRIVATE", "protected recovery or coordinated regeneration; never Git"),
    "postgres_monitor_secret": ("PRIVATE", "protected recovery or coordinated regeneration; never Git"),
}

def main():
    raw = sys.stdin.read()
    decoder = json.JSONDecoder()
    cfg, n = decoder.raw_decode(raw.lstrip())
    tail = raw.lstrip()[n:].lstrip()
    containers, n = decoder.raw_decode(tail)
    volume_lists = json.loads(tail[n:].strip())
    labelled = set(volume_lists["labelled"])
    existing = set(volume_lists["existing"])
    if not labelled <= existing:
        raise ValueError("volume inventory changed during inspection")
    project = cfg["name"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", project):
        raise ValueError("invalid project")
    declared = cfg.get("volumes", {})
    actual = {}
    issues = []
    for key, definition in declared.items():
        name = (definition or {}).get("name", project+"_"+key)
        if name in actual:
            raise ValueError("duplicate volume mapping")
        actual[name] = key
    usage = {name: [] for name in labelled | set(actual)}
    for c in containers:
        labels = c["Config"].get("Labels") or {}
        if labels.get("com.docker.compose.project") != project:
            raise ValueError("foreign container")
        service = labels.get("com.docker.compose.service", "")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", service):
            raise ValueError("invalid service")
        state = c["State"]["Status"]
        for mount in c.get("Mounts", []):
            if mount.get("Type") != "volume":
                continue
            name = mount["Name"]
            dest = mount["Destination"]
            if not re.fullmatch(r"/[A-Za-z0-9_./-]+",dest):
                raise ValueError("unexpected mount destination")
            usage.setdefault(name, []).append((service,state,"RW" if mount.get("RW") else "RO",dest))
            if name not in existing:
                issues.append("mounted volume missing from Docker inventory: "+service)
    print("Project:",project)
    print("Declared volumes:",len(declared),"existing project-labelled volumes:",len(labelled))
    print("Containers inspected (including stopped):",len(containers))
    for name in sorted(usage):
        key = actual.get(name)
        consumers=usage[name]
        if key is None and name == project+"_mobile_node_modules" and name in labelled and not consumers:
            key="mobile_node_modules"
        kind, action = POLICY.get(key, ("REVIEW", "unclassified; establish ownership and consistency before backup"))
        live=sorted({s for s,st,rw,dest in consumers if st in ("running","restarting","paused") and rw=="RW"})
        all_consumers=sorted({s+":"+st+":"+rw+":"+dest for s,st,rw,dest in consumers})
        print(f"VOLUME {key or 'undeclared'} | {name} | {'PRESENT' if name in existing else 'ABSENT'} | {kind}")
        print("  project label:", "yes" if name in labelled else "no")
        print("  consumers:",", ".join(all_consumers) or "none")
        print("  active writers:",", ".join(live) or "none")
        print("  recovery:",action)
        if key not in POLICY:
            issues.append("unclassified volume: "+name)
        if key in POLICY and name not in existing and key!="mobile_node_modules":
            issues.append("required volume absent: "+name)
    print("PRIVATE CONFIG: infra/.env and infra/.local-ca require protected independent backup.")
    print("GENERATED: textfile metrics are rebuilt from live sources; do not restore stale snapshots.")
    print("SOURCE: tracked Compose/configs are restored from Git, not live container copies.")
    print("LIMIT: no volume contents read; no archive created; no data or services changed.")
    for issue in sorted(set(issues)):
        print("REVIEW:",issue)
    print("SUMMARY volume_inventory",len(usage),"review",len(set(issues)))
    return 2 if issues else 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("FAIL recovery inventory:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)
