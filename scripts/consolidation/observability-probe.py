#!/usr/bin/env python3
"""Read-only capability probe. stdin: Docker IDs and names from host orchestrator.
No Docker socket, .env, credentials, raw API responses or writes.
"""
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
ID = re.compile(r"(?<![0-9a-f])([0-9a-f]{64})(?![0-9a-f])")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,200}")

def get(url):
    with OPENER.open(url, timeout=20) as response:
        raw = response.read(32 * 1024 * 1024 + 1)
        if len(raw) > 32 * 1024 * 1024:
            raise ValueError("response too large")
        return json.loads(raw)

def query(expression):
    data = get("http://prometheus:9090/api/v1/query?" +
               urllib.parse.urlencode({"query": expression}))
    if data.get("status") != "success" or data["data"]["resultType"] != "vector":
        raise ValueError("unexpected Prometheus result")
    return data["data"]["result"]

def fresh(row, seconds=60):
    ts, value = map(float, row["value"])
    now = time.time()
    return math.isfinite(value) and 0 <= now - ts <= seconds and 0 <= now - value <= seconds

def main():
    expected = {}
    for line in sys.stdin:
        cid, name = line.strip().split()
        if not ID.fullmatch(cid) or not NAME.fullmatch(name) or cid in expected or name in expected.values():
            raise ValueError("invalid Docker inventory")
        expected[cid] = name
    if not expected:
        raise ValueError("empty Docker inventory")
    last = query('container_last_seen{job="cadvisor"}')
    ids = {}
    for row in last:
        path = row.get("metric", {}).get("id", "")
        match = ID.search(path)
        if match and match[1] in expected and fresh(row):
            ids.setdefault(match[1], set()).add(path)
    mapped = {cid: next(iter(paths)) for cid, paths in ids.items() if len(paths) == 1}
    print(f"cAdvisor metric IDs fresh and unique: {len(mapped)}/{len(expected)}")
    for cid in sorted(expected.keys() - mapped.keys()):
        print("REVIEW: missing/ambiguous metric ID:", expected[cid])

    # Observe the existing collector contract before proposing a replacement.
    stamp = query('cjbank_container_identity_snapshot_timestamp_seconds{job="node-exporter"}')
    valid_stamp = len(stamp) == 1 and fresh(stamp[0], 120)
    identity = query('cjbank_container_identity_info{job="node-exporter"}')
    active_pairs = {(r["metric"].get("id"), r["metric"].get("container_name"))
                    for r in identity if float(r["value"][1]) == 1}
    expected_pairs = {(path, expected[cid]) for cid, path in mapped.items()}
    print("Existing snapshot fresh:", valid_stamp)
    print(f"Existing identity pairs matching inventory: {len(active_pairs & expected_pairs)}/{len(expected)}")
    print("Existing unexpected pairs:", len(active_pairs - expected_pairs))

    # cAdvisor API v1.2 is read-only; some installations have no Docker aliases.
    try:
        data = get("http://cadvisor:8080/api/v1.2/docker/")
    except Exception as exc:
        print("REVIEW: Docker alias API unavailable:", type(exc).__name__)
        return 2
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = [data] if "name" in data else list(data.values())
    else:
        rows = []
    matches = set()
    ambiguous = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        path = row.get("name", "")
        aliases = row.get("aliases") or []
        if not isinstance(path, str) or not isinstance(aliases, list):
            continue
        aliases = [a.lstrip("/") for a in aliases if isinstance(a, str)]
        candidates = set(ID.findall(path))
        for alias in aliases:
            if ID.fullmatch(alias):
                candidates.add(alias)
        for cid in candidates & expected.keys():
            if expected[cid] in aliases and mapped.get(cid) == path:
                matches.add(cid)
            elif expected[cid] in aliases:
                ambiguous.add(cid)
    proven = matches - ambiguous
    print(f"cAdvisor API aliases matching Docker inventory and Prometheus IDs: {len(proven)}/{len(expected)}")
    for cid in sorted(expected.keys() - proven):
        print("REVIEW: alias not proven:", expected[cid])
    try:
        cycle = query('cjbank_autoscaler_cycle_timestamp_seconds{job="node-exporter"}')
        print("Autoscaler snapshot fresh (<180s):", len(cycle) == 1 and fresh(cycle[0], 180))
    except Exception as exc:
        print("REVIEW: autoscaler snapshot unavailable:", type(exc).__name__)
    if len(proven) != len(expected):
        print("REVIEW: retain current collector; API parity not proven.")
        return 2
    print("PASS: API alias parity at this instant; migration and recurring collection still require validation.")
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("FAIL: observability probe:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
