#!/usr/bin/env python3
"""Sample a local Prometheus baseline without altering application data.

Default: 5 minutes at 15-second intervals. Output is JSON Lines with exact sample
timestamps; it must be collected from a running, representative environment.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

QUERIES: dict[str, str] = {
    "availability_percent": '100 * avg(up{job=~"frontend|auth-service|accounts-api|payments-service"})',
    "total_rps": "sum(rate(bank_http_requests_total[1m]))",
    "average_api_latency_seconds": (
        'sum(rate(bank_http_request_duration_seconds_sum{servico=~"auth-service|accounts-api|payments-service"}[5m])) '
        '/ clamp_min(sum(rate(bank_http_request_duration_seconds_count{servico=~"auth-service|accounts-api|payments-service"}[5m])), 1e-9)'
    ),
    "failed_login_rate": 'sum(rate(bank_login_attempts_total{result="failure"}[5m]))',
    "transfer_failure_rate": (
        'sum(rate(bank_transfers_total{status="failed"}[5m])) '
        '/ clamp_min(sum(rate(bank_transfers_total[5m])), 1e-9)'
    ),
    "container_cpu_cores": (
        'sum(rate(container_cpu_usage_seconds_total{container_label_com_docker_compose_service!=""}[5m]))'
    ),
    "container_memory_bytes": (
        'sum(container_memory_usage_bytes{container_label_com_docker_compose_service!=""})'
    ),
    "postgres_up": "min(pg_up)",
    "postgres_sessions": "sum(pg_stat_activity_count)",
}


def query_prometheus(base_url: str, promql: str) -> float | None:
    url = base_url.rstrip("/") + "/api/v1/query?" + urlencode({"query": promql})
    try:
        with urlopen(url, timeout=8) as response:
            payload = json.loads(response.read(2_000_000).decode("utf-8"))
    except (OSError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Prometheus query failed: {type(exc).__name__}: {exc}") from exc
    if payload.get("status") != "success":
        raise RuntimeError(f"Prometheus query failed: {payload.get('error', 'unknown API error')}")
    results = payload.get("data", {}).get("result", [])
    if not results:
        return None
    values = [float(item["value"][1]) for item in results]
    if not all(math.isfinite(value) for value in values):
        raise RuntimeError("Prometheus returned a non-finite sample")
    return sum(values)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prometheus-url", default="http://127.0.0.1:9090")
    parser.add_argument("--duration-seconds", type=int, default=300)
    parser.add_argument("--interval-seconds", type=int, default=15)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    if args.duration_seconds < 30:
        parser.error("--duration-seconds must be at least 30")
    if args.interval_seconds < 5 or args.interval_seconds > args.duration_seconds:
        parser.error("--interval-seconds must be >= 5 and <= duration")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or Path("evidence/baseline") / f"baseline-{stamp}.jsonl"
    output.parent.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    deadline = start + args.duration_seconds
    samples = 0
    collected: dict[str, list[float]] = {key: [] for key in QUERIES}

    with output.open("w", encoding="utf-8") as stream:
        metadata = {
            "type": "metadata",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "prometheus_url": args.prometheus_url,
            "duration_seconds_requested": args.duration_seconds,
            "interval_seconds": args.interval_seconds,
            "query_names": list(QUERIES),
            "note": "baseline observations from the running lab; not a production SLA",
        }
        stream.write(json.dumps(metadata, ensure_ascii=False) + "\n")
        stream.flush()
        while True:
            now = datetime.now(timezone.utc)
            row: dict[str, object] = {
                "type": "sample",
                "timestamp": now.isoformat(),
                "elapsed_seconds": round(time.monotonic() - start, 3),
                "metrics": {},
            }
            for name, promql in QUERIES.items():
                value = query_prometheus(args.prometheus_url, promql)
                row["metrics"][name] = value
                if value is not None:
                    collected[name].append(value)
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            samples += 1
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(args.interval_seconds, remaining))

        summary: dict[str, object] = {"type": "summary", "sample_count": samples, "metrics": {}}
        for name, values in collected.items():
            if not values:
                summary["metrics"][name] = {"available": False}
                continue
            ordered = sorted(values)
            p95_index = min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)
            summary["metrics"][name] = {
                "available": True,
                "valid_samples": len(values),
                "min": min(values),
                "mean": statistics.fmean(values),
                "p95": ordered[p95_index],
                "max": max(values),
            }
        summary["finished_at"] = datetime.now(timezone.utc).isoformat()
        stream.write(json.dumps(summary, ensure_ascii=False) + "\n")

    unavailable = [name for name, values in collected.items() if not values]
    print(f"Baseline written: {output}")
    print(f"Samples: {samples}; duration requested: {args.duration_seconds}s; interval: {args.interval_seconds}s")
    for name, values in collected.items():
        if values:
            print(f"{name}: min={min(values):.4f}, mean={statistics.fmean(values):.4f}, max={max(values):.4f}, n={len(values)}")
        else:
            print(f"{name}: no data")
    required_missing = [name for name in ("availability_percent", "postgres_up") if name in unavailable]
    if unavailable:
        print("Baseline has missing optional series: " + ", ".join(unavailable), file=sys.stderr)
    if required_missing:
        print("Baseline unusable; required series missing: " + ", ".join(required_missing), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
