#!/usr/bin/env bash
# Run once on the authorized local lab host, not concurrently with other .env editors.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
python3 - <<'PY'
import os
import re
import secrets
import tempfile
from pathlib import Path

p = Path("infra/.env")
if not p.is_file() or p.is_symlink():
    raise SystemExit("Configure infra/.env original antes de ativar PQC.")
lines = p.read_text(encoding="utf-8").splitlines()
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        k = k.strip()
        if k in values:
            raise SystemExit("Variavel duplicada no .env: " + k)
        values[k] = v.strip()
enabled = values.get("PQC_RECEIPT_ENABLED", "false").lower()
if enabled not in ("true", "false"):
    raise SystemExit("PQC_RECEIPT_ENABLED invalido")
seed = values.get("PQC_RECEIPT_SEED", "")
if not seed:
    if enabled == "true":
        raise SystemExit("Chave PQC ausente em instalacao habilitada; restaure backup.")
    seed = secrets.token_hex(32)
if not re.fullmatch(r"[0-9a-fA-F]{64}", seed) or len(set(seed.lower())) == 1:
    raise SystemExit("Chave PQC invalida; nao sobrescrever automaticamente.")
updates = {"PQC_RECEIPT_ENABLED": "true", "PQC_RECEIPT_SEED": seed}
result = []
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        k = line.split("=", 1)[0].strip()
        if k in updates:
            result.append(k + "=" + updates.pop(k))
            continue
    result.append(line)
result.extend(k + "=" + v for k, v in updates.items())
fd, name = tempfile.mkstemp(prefix=".pqc-env-", suffix=".env", dir=p.parent)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write("\n".join(result) + "\n")
        out.flush()
        os.fsync(out.fileno())
    os.chmod(name, 0o600)
    os.replace(name, p)
finally:
    if os.path.exists(name):
        os.unlink(name)
print("PASS: seed ML-DSA preservada/criada, assinatura habilitada; nenhum segredo exibido.")
PY
