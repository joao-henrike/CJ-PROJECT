import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

import yaml
from fastapi import FastAPI, Header, HTTPException, Request, Response

app = FastAPI(title="MITRE Alert Receiver")

def load_token():
    token_file = os.environ.get("MITRE_WEBHOOK_TOKEN_FILE")
    if token_file:
        value = Path(token_file).read_text(encoding="utf-8").strip()
        if len(value) < 32:
            raise RuntimeError("MITRE webhook credential is invalid")
        return value
    return os.environ.get("MITRE_WEBHOOK_TOKEN", "")


TOKEN = load_token()
OUTPUT = Path(os.environ.get(
    "MITRE_EVENTS_FILE", "/app/output/events.jsonl"
))
MAPPING_FILE = Path(os.environ.get(
    "MITRE_MAPPING_FILE", "/app/alert-technique-mapping.yml"
))

write_lock = Lock()
# Bounded labels; counters reflect this process lifetime, not historical JSONL.
EVENT_COUNTS = {
    (origin, state, kind): 0
    for origin in ("alertmanager", "zabbix")
    for state in ("firing", "resolved", "other")
    for kind in ("diagnostic", "operational")
}
WRITE_FAILURES = 0


def storage_ready():
    return (OUTPUT.parent.is_dir()
            and os.access(OUTPUT.parent, os.W_OK | os.X_OK)
            and (not OUTPUT.exists() or
                 (OUTPUT.is_file() and os.access(OUTPUT, os.W_OK))))



def authenticate(authorization):
    if not TOKEN:
        raise HTTPException(503, "Webhook token not configured")

    expected = f"Bearer {TOKEN}"

    if not authorization or not secrets.compare_digest(
        authorization, expected
    ):
        raise HTTPException(401, "Unauthorized")


def load_mappings():
    if not MAPPING_FILE.exists():
        return []

    with MAPPING_FILE.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file) or {}

    return data.get("mappings", [])


def find_mapping(alert_name=None, trigger_name=None):
    for item in load_mappings():
        source = item.get("source", {})

        if alert_name and source.get("prometheus_alertname") == alert_name:
            return item

        if trigger_name and source.get("zabbix_trigger") == trigger_name:
            return item

    return {}


def normalize(
    origin,
    asset,
    alert_name,
    severity,
    status,
    timestamp=None,
    technique_id=None,
    tactic=None,
    confidence=None,
    link=None,
    fingerprint=None,
    purpose=None,
):
    mapping = find_mapping(
        alert_name=alert_name if origin == "alertmanager" else None,
        trigger_name=alert_name if origin == "zabbix" else None,
    )

    technique_id = technique_id or mapping.get("technique_id")
    tactic = tactic or mapping.get("tactic")
    confidence = confidence or mapping.get("confidence")

    return {
        "timestamp": timestamp or datetime.now(
            timezone.utc
        ).isoformat(),
        "origin": origin,
        "asset": asset or "unknown",
        "technique_id": technique_id,
        "tactic": tactic,
        "confidence": confidence,
        "severity": severity,
        "link": link,
        "status": status,
        "alert_name": alert_name,
        "fingerprint": fingerprint,
        "purpose": "diagnostic-test" if purpose == "diagnostic-test" else "operational",
    }


def save_event(event):
    global WRITE_FAILURES
    with write_lock:
        try:
            OUTPUT.parent.mkdir(parents=True, exist_ok=True)
            with OUTPUT.open("a", encoding="utf-8") as file:
                file.write(json.dumps(event, ensure_ascii=False) + "\n")
        except OSError:
            WRITE_FAILURES += 1
            raise
        state = event.get("status")
        state = state if state in ("firing", "resolved") else "other"
        kind = "diagnostic" if event["purpose"] == "diagnostic-test" else "operational"
        EVENT_COUNTS[(event["origin"], state, kind)] += 1


@app.get("/health")
def health():
    if not TOKEN or not storage_ready() or not MAPPING_FILE.is_file() or not os.access(MAPPING_FILE, os.R_OK):
        raise HTTPException(503, "Receiver prerequisites unavailable")
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    with write_lock:
        lines = [
            "# HELP cjbank_mitre_events_persisted_total Events appended successfully by this process.",
            "# TYPE cjbank_mitre_events_persisted_total counter",
        ]
        for (origin, state, kind), count in sorted(EVENT_COUNTS.items()):
            lines.append(f'cjbank_mitre_events_persisted_total{{origin="{origin}",status="{state}",kind="{kind}"}} {count}')
        lines += [
            "# HELP cjbank_mitre_write_failures_total Failed event append operations.",
            "# TYPE cjbank_mitre_write_failures_total counter",
            f"cjbank_mitre_write_failures_total {WRITE_FAILURES}",
            "# HELP cjbank_mitre_storage_writable Current permission-based storage readiness.",
            "# TYPE cjbank_mitre_storage_writable gauge",
            f"cjbank_mitre_storage_writable {int(storage_ready())}",
        ]
    return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")


@app.post("/webhook/alertmanager")
async def receive_alertmanager(
    request: Request,
    authorization: str | None = Header(default=None),
):
    authenticate(authorization)
    payload = await request.json()

    alerts = payload.get("alerts", [])
    processed = 0

    for alert in alerts:
        labels = alert.get("labels", {})

        event = normalize(
            origin="alertmanager",
            asset=(
                labels.get("asset")
                or labels.get("host")
                or labels.get("instance")
            ),
            alert_name=labels.get("alertname"),
            severity=labels.get("severity"),
            status=alert.get("status", payload.get("status")),
            timestamp=(alert.get("endsAt") if alert.get("status", payload.get("status")) == "resolved" else alert.get("startsAt")),
            technique_id=labels.get("mitre_technique"),
            tactic=labels.get("mitre_tactic"),
            confidence=labels.get("confidence"),
            link=alert.get("generatorURL"),
            fingerprint=alert.get("fingerprint"),
            purpose=labels.get("purpose"),
        )

        save_event(event)
        processed += 1

    return {"status": "accepted", "processed": processed}


@app.post("/webhook/zabbix")
async def receive_zabbix(
    request: Request,
    authorization: str | None = Header(default=None),
):
    authenticate(authorization)
    payload = await request.json()

    event = normalize(
        origin="zabbix",
        asset=payload.get("host_name"),
        alert_name=payload.get("event_name"),
        severity=payload.get("severity"),
        status=payload.get("status"),
        timestamp=payload.get("timestamp"),
        technique_id=payload.get("technique_id"),
        tactic=payload.get("tactic"),
        confidence=payload.get("confidence"),
        link=payload.get("event_url"),
        fingerprint=payload.get("event_id"),
    )

    save_event(event)

    return {"status": "accepted", "processed": 1}
