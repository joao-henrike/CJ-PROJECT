#!/usr/bin/env python3
"""CJ Bank identity collector: shadow by default; explicit live textfile mode."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("probe", HERE / "observability-probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
PROJECT = re.compile(r"[a-z0-9][a-z0-9_-]*")
STATE = Path("/state/identity.json")

def candidate(project, rows, samples):
    """Cross-reference fresh Prometheus paths with cAdvisor aliases.
    Prefix discovery is provisional: independent Docker parity is mandatory.
    """
    if not PROJECT.fullmatch(project):
        raise ValueError("invalid project")
    paths = {}
    for row in samples:
        path = row.get("metric", {}).get("id", "")
        found = probe.ID.findall(path)
        if len(found) == 1 and probe.fresh(row):
            paths.setdefault(found[0], set()).add(path)
    if isinstance(rows, dict):
        rows = [rows] if "name" in rows else list(rows.values())
    if not isinstance(rows, list):
        raise ValueError("invalid cAdvisor response")
    result = {}
    used_names = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        path = row.get("name", "")
        aliases = row.get("aliases") or []
        if not isinstance(path, str) or not isinstance(aliases, list):
            continue
        aliases = {a.lstrip("/") for a in aliases if isinstance(a, str)}
        names = {a for a in aliases if a.startswith(project+"-") and probe.NAME.fullmatch(a)}
        labels = (row.get("spec") or {}).get("labels") or {}
        declared = labels.get("com.docker.compose.project")
        if declared and declared != project:
            if names:
                raise ValueError("project label conflicts with alias")
            continue
        if not names:
            if declared == project:
                raise ValueError("project container missing name")
            continue
        ids = set(probe.ID.findall(path)) | {a for a in aliases if probe.ID.fullmatch(a)}
        if len(ids) != 1 or len(names) != 1:
            raise ValueError("ambiguous identity")
        cid, name = next(iter(ids)), next(iter(names))
        if paths.get(cid) != {path}:
            raise ValueError("missing or ambiguous fresh metric")
        if cid in result or name in used_names:
            raise ValueError("duplicate identity")
        result[cid] = {"id": path, "container_name": name}
        used_names.add(name)
    if not result:
        raise ValueError("empty candidate")
    return result

def publish(data, target=STATE):
    if target.is_symlink() or not target.parent.is_dir():
        raise ValueError("invalid state path")
    fd, name = tempfile.mkstemp(prefix=".identity-", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, target)
    finally:
        if os.path.exists(name):
            os.unlink(name)

METRICS = Path("/metrics/container-identity.prom")
def publish_live(data, target=METRICS):
    """Keep the established metric names and use atomic replacement."""
    if target.is_symlink() or (target.exists() and not target.is_file()) or not target.parent.is_dir():
        raise ValueError("invalid textfile path")
    lines = [
        "# TYPE cjbank_container_identity_info gauge",
    ]
    for row in sorted(data["containers"].values(), key=lambda r: r["id"]):
        path, name = row["id"], row["container_name"]
        if not re.fullmatch(r"/[A-Za-z0-9_./:-]+", path) or not probe.NAME.fullmatch(name):
            raise ValueError("invalid metric label")
        lines.append(f'cjbank_container_identity_info{{id="{path}",container_name="{name}"}} 1')
    lines.extend([
        "# TYPE cjbank_container_identity_snapshot_timestamp_seconds gauge",
        f'cjbank_container_identity_snapshot_timestamp_seconds {data["timestamp"]:.6f}',
    ])
    fd, temporary = tempfile.mkstemp(prefix=".identity-live-", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")
            stream.flush()
            os.fchmod(stream.fileno(), 0o644)
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

def loop(project, live=False):
    sequence = 0
    previous = {}
    while True:
        try:
            rows = probe.get("http://cadvisor:8080/api/v1.2/docker/")
            samples = probe.query('container_last_seen{job="cadvisor"}')
            result = candidate(project, rows, samples)
            fresh_paths = {r["metric"].get("id") for r in samples if probe.fresh(r)}
            if any(row["id"] in fresh_paths for cid, row in previous.items() if cid not in result):
                raise ValueError("previous identity disappeared while still fresh")
            sequence += 1
            data = {"project": project, "timestamp": time.time(), "sequence": sequence, "containers": result}
            if live:
                publish_live(data)
            publish(data)
            previous = result
            print("PASS live snapshot" if live else "PASS shadow snapshot", sequence, "identities", len(result), flush=True)
        except Exception as exc:
            # Keep the last valid file, but never renew its timestamp on failure.
            print("REVIEW shadow cycle:", type(exc).__name__, flush=True)
        time.sleep(30)

def check(project, require_live=False):
    expected = {}
    for line in sys.stdin:
        cid, name = line.strip().split()
        if not probe.ID.fullmatch(cid) or not probe.NAME.fullmatch(name) or cid in expected or name in expected.values():
            raise ValueError("invalid inventory")
        expected[cid] = name
    data = json.loads(STATE.read_text(encoding="utf-8"))
    assert data["project"] == project
    age = time.time() - data["timestamp"]
    assert 0 <= age < 90
    found = {cid: row["container_name"] for cid, row in data["containers"].items()}
    missing = expected.keys() - found.keys()
    extra = found.keys() - expected.keys()
    mismatch = {cid for cid in expected.keys() & found.keys() if expected[cid] != found[cid]}
    print("shadow sequence:", data["sequence"], "age seconds:", round(age))
    print("Docker inventory:", len(expected), "shadow identities:", len(found))
    print("missing:", len(missing), "extra:", len(extra), "name mismatch:", len(mismatch))
    assert expected and expected == found
    # Compare with currently published metrics, including exact cgroup path.
    live = probe.query('cjbank_container_identity_info{job="node-exporter"}')
    stamp = probe.query('cjbank_container_identity_snapshot_timestamp_seconds{job="node-exporter"}')
    assert len(stamp) == 1 and probe.fresh(stamp[0], 120)
    if require_live:
        assert abs(float(stamp[0]["value"][1]) - data["timestamp"]) < 0.01, "live snapshot not scraped yet"
    current = {(r["metric"].get("id"), r["metric"].get("container_name"))
               for r in live if float(r["value"][1]) == 1}
    shadow = {(r["id"], r["container_name"]) for r in data["containers"].values()}
    print("live/shadow exact matches:", len(current & shadow), "/", len(shadow))
    assert current == shadow
    print("PASS: independent Docker and existing collector parity")
    return data["sequence"]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("run", "check", "publish", "check-live"))
    parser.add_argument("project")
    args = parser.parse_args()
    if not PROJECT.fullmatch(args.project):
        parser.error("invalid project")
    if args.mode in ("run", "publish"):
        loop(args.project, live=args.mode == "publish")
    else:
        check(args.project, require_live=args.mode == "check-live")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL shadow:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
