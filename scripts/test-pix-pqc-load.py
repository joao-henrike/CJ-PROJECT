#!/usr/bin/env python3
"""Finite, paced benchmark for the authorized local CJ Bank academic lab."""
import argparse
import concurrent.futures as cf
import importlib.util
import json
import math
import pathlib
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("live_pix", ROOT / "scripts/test-pix-pqc-live.py")
live = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)

# Fixed profiles; each workflow makes four requests.
STAGES = ((1, 10), (2, 20), (4, 40))
SYSTEM_STAGES = ((1, 20), (2, 40), (4, 80), (5, 100))

def percentile(values, percent):
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[max(0, math.ceil(len(ordered) * percent / 100) - 1)], 2)

def summary(values):
    return {"samples": len(values), "p50_ms": percentile(values, 50),
            "p95_ms": percentile(values, 95), "p99_ms": percentile(values, 99),
            "max_ms": round(max(values), 2) if values else None}

def docker_sample():
    """Best effort point-in-time sample; never enumerate unrelated containers."""
    try:
        result = subprocess.run(live.DC + ["ps", "-q"], cwd=ROOT, check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=8)
        ids = result.stdout.split()
        if not ids:
            return []
        out = subprocess.run(["sudo", "docker", "stats", "--no-stream", "--format", "{{json .}}", *ids],
                             check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             text=True, timeout=12).stdout
        return [json.loads(line) for line in out.splitlines() if line.strip()]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="create a pair of synthetic accounts and capped Pix traffic")
    parser.add_argument("--system-profile", action="store_true", help="fixed longer local benchmark")
    parser.add_argument("--check", action="store_true", help="test statistics and fixed workload without network")
    opt = parser.parse_args()
    if opt.check:
        assert summary([1, 2, 3, 4, 5])["p95_ms"] == 5
        assert sum(count for _, count in STAGES) == 70
        assert max(rate for rate, _ in STAGES) == 4
        assert sum(n for _, n in SYSTEM_STAGES) == 240
        assert max(rate for rate, _ in SYSTEM_STAGES) == 5
        print("PASS: benchmark statistics and fixed workload contract")
        return
    if not opt.apply:
        parser.error("Use --apply somente na instalacao academica local autorizada.")
    stages = SYSTEM_STAGES if opt.system_profile else STAGES
    total = sum(n for _, n in stages)
    report = {"schema": "cjbank.pix-load.v1", "status": "FAIL", "stages": [],
              "tls": "TLS1.3 X25519MLKEM768 exclusive", "scope": "loopback academic lab",
              "limits": {"max_workflows": total, "max_parallel": max(r for r, _ in stages)}}
    tokens = []
    rows = []
    records = []
    all_ids = []
    stage_records = []
    expected = [100000, 50000]
    def balance():
        return [live.request("GET", "/api/accounts/balance/me", token=t)["balanceCents"] for t in tokens]
    try:
        subprocess.run(["sudo", "-v"], check=True)
        live.request("GET", "/tls-health")
        key = live.container_json("accounts-api", live.PUBLIC)
        assert key["algorithm"] == "ML-DSA-65"
        for label, cents in (("a", expected[0]), ("b", expected[1])):
            suffix = secrets.token_hex(6)
            rows.append({"name": f"LAB PQC LOAD {label} {suffix}",
                         "username": f"pqc_lab_load_{label}_{suffix}",
                         "number": f"PQC-{suffix}", "password": secrets.token_urlsafe(32), "balance": cents})
        ids = live.container_json("auth-service", live.SEED, rows)
        assert len(ids) == 2 and ids[0] != ids[1]
        report["test_accounts"] = [r["number"] for r in rows]
        for row, customer in zip(rows, ids):
            login = live.request("POST", "/api/auth/login", data={"username": row["username"], "password": row["password"]})
            tokens.append(login["token"])
            assert login["customer"]["id"] == customer
            assert live.request("GET", "/api/accounts/balance/me", token=tokens[-1])["accountNumber"] == row["number"]
        keys = [live.request("POST", "/api/pix/keys", 201, token=t, data={"keyType": "random"})["value"] for t in tokens]
        assert keys[0] != keys[1] and balance() == expected
        for token in tokens:
            assert live.request("GET", "/api/accounts/pqc/receipt-key", token=token) == key
        print("PASS: contas novas, TLS hibrido, login e chave de verificacao.", flush=True)
        report["baseline_resources"] = [] if opt.system_profile else docker_sample()

        def workflow(index):
            src, dst = index % 2, 1 - index % 2
            timings = {}
            begin = time.monotonic()
            def timed(label, method, path, **kwargs):
                start = time.monotonic()
                try:
                    return live.request(method, path, **kwargs)
                finally:
                    timings[label] = (time.monotonic() - start) * 1000
            try:
                tx = timed("pix", "POST", "/api/pix/transfers", expected=201,
                           token=tokens[src], data={"pixKey": keys[dst], "amountCents": 1},
                           idem=secrets.token_hex(16))
                assert tx["status"] == "success" and tx["amountCents"] == 1
                txid = tx["transactionId"]
                path = f"/api/accounts/transactions/{txid}"
                ordinary = timed("receipt", "GET", path, token=tokens[src])
                envelope = timed("signed_receipt", "GET", path + "/signed-receipt", token=tokens[src])
                timed("balance", "GET", "/api/accounts/balance/me", token=tokens[dst])
                return {"ok": True, "src": src, "id": txid,
                        "record": {"id": txid, "cents": 1, "direction": "out", "ordinary": ordinary, "envelope": envelope},
                        "timings": timings, "elapsed_ms": (time.monotonic()-begin)*1000}
            except Exception as exc:
                # No response body, tokens, password, or retry of a possibly committed Pix.
                return {"ok": False, "error": type(exc).__name__,
                        "reason": str(exc) if isinstance(exc, RuntimeError) else "validation or connection failed",
                        "timings": timings, "elapsed_ms": (time.monotonic()-begin)*1000}

        for rate, count in stages:
            start = time.monotonic()
            outcomes = []
            print(f"ETAPA: {rate} fluxos/s planejados, {count} Pix de R$ 0,01, max {rate} simultaneos", flush=True)
            with cf.ThreadPoolExecutor(max_workers=rate) as pool, cf.ThreadPoolExecutor(max_workers=1) as sampler:
                sample = None if opt.system_profile else sampler.submit(docker_sample)
                # Batches are separated by at least one second, no backlog or catch-up.
                # If any workflow fails, drain only the current batch and stop ramping.
                for offset in range(0, count, rate):
                    if opt.system_profile:
                        available_kib = next(int(line.split()[1]) for line in pathlib.Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
                        if available_kib < 1024 * 1024:
                            break
                    tick = time.monotonic()
                    batch = list(pool.map(workflow, range(len(all_ids)+offset, len(all_ids)+offset+rate)))
                    outcomes.extend(batch)
                    if any(not row["ok"] for row in batch):
                        break
                    time.sleep(max(0.0, 1.0 - (time.monotonic()-tick)))
                elapsed = time.monotonic()-start
                resources = sample.result() if sample is not None else []
            succeeded = [row for row in outcomes if row["ok"]]
            reqs = [ms for row in outcomes for ms in row["timings"].values()]
            stage = {"target_workflows_s": rate, "planned": count, "attempted": len(outcomes),
                     "succeeded": len(succeeded), "failed": len(outcomes)-len(succeeded),
                     "elapsed_s": round(elapsed, 3),
                     "workflows_s": round(len(succeeded)/max(elapsed, .001), 3),
                     "http_attempts_s": round(len(reqs)/max(elapsed, .001), 3),
                     "http_latency": summary(reqs),
                     "workflow_latency": summary([row["elapsed_ms"] for row in outcomes]),
                     "by_route": {label: summary([row["timings"][label] for row in outcomes if label in row["timings"]])
                                  for label in ("pix","receipt","signed_receipt","balance")},
                     "resources_sample": resources,
                     "errors": [{"type": row["error"], "reason": row["reason"]} for row in outcomes if not row["ok"]]}
            report["stages"].append(stage)
            print(json.dumps({k:v for k,v in stage.items() if k != "resources_sample"}, ensure_ascii=False), flush=True)
            if stage["failed"] or len(outcomes) != count:
                raise RuntimeError("Etapa abortada apos erro; Pix possivelmente efetivado nao sera repetido.")
            stage_records = [row["record"] for row in succeeded]
            all_ids.extend(row["id"] for row in succeeded)
            assert len(set(all_ids)) == len(all_ids)
            for row in succeeded:
                expected[row["src"]] -= 1
                expected[1-row["src"]] += 1
            assert balance() == expected and sum(expected) == 150000
            verified = live.container_json("accounts-api", live.VERIFY, {"key":key, "records":stage_records})
            assert verified == {"verified":len(stage_records)}
            records.extend(stage_records)
            stage["verified_receipts"] = len(stage_records)
            stage["balances_cents"] = expected[:]
            print(f"PASS: {len(stage_records)} assinaturas e adulteracoes rejeitadas; total preservado.", flush=True)
            # Conservative laboratory guard, not an availability guarantee.
            if stage["http_latency"]["p95_ms"] > 1000:
                raise RuntimeError("P95 HTTP acima de 1000 ms; escalada interrompida.")
        assert len(all_ids) == len(records) == total
        report["status"] = "PASS"
        report["verified_receipts"] = len(records)
        report["final_balances_cents"] = balance()
        print(f"PASS: {total} fluxos Pix, {total*4} requisicoes medidas, comprovantes verificados e ledger consistente.")
    except (Exception, KeyboardInterrupt) as exc:
        report["status"] = "FAIL"
        report["failure"] = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
        print("FAIL:", report["failure"], file=sys.stderr)
    finally:
        cleanup_ok = True
        for token in tokens:
            try:
                sessions = live.request("GET", "/api/accounts/security/sessions", token=token)["items"]
                current = [s for s in sessions if s["current"] and not s["revoked"]]
                assert len(current) == 1
                sid = urllib.parse.quote(current[0]["sessionId"], safe="")
                live.request("DELETE", "/api/accounts/security/sessions/" + sid, token=token)
                live.request("GET", "/api/accounts/balance/me", 401, token=token)
            except Exception:
                cleanup_ok = False
        report["sessions_revoked"] = cleanup_ok
        if not cleanup_ok:
            report["status"] = "FAIL"
            print("WARN: revogacao de sessao nao confirmada.", file=sys.stderr)
        with tempfile.NamedTemporaryFile(mode="w", prefix="cj-pix-pqc-load-", suffix=".json",
                                         dir="/tmp", delete=False, encoding="utf-8") as out:
            json.dump(report, out, ensure_ascii=False, indent=2)
            print("Relatorio:", out.name, flush=True)
        print("RESULTADO:", report["status"])
    if report["status"] != "PASS":
        sys.exit(1)

if __name__ == "__main__":
    main()
