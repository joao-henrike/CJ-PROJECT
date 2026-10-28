#!/usr/bin/env bash
set -uo pipefail

# ================================================================
# CJ-PROJECT / BANCO AURORA
# VALIDADOR EXTREMO DE PROJETO
#
# - Git e estrutura do repositório
# - Segredos e configuração de ambiente
# - Compose, imagens, containers, saúde e réplicas
# - Portas publicadas, isolamento e redes
# - PostgreSQL e papéis de privilégio reduzido
# - Nginx, JavaScript, Python, Shell e YAML
# - Backend tests isolados
# - Firewall HTTP e isolamento de rede
# - Prometheus, Grafana, Loki e Alertmanager
# - Zabbix API, datasource e host PostgreSQL
# - Persistência e mounts read-only
#
# NÃO executa down -v.
# NÃO reinicia a aplicação.
# NÃO executa migrações no banco real.
# ================================================================

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 2

STAMP="$(date +%Y%m%d-%H%M%S)"
REPORT="/tmp/cj-project-validation-${STAMP}.log"
TEST_PROJECT="cj-project-validation-${STAMP}"

touch "$REPORT"
exec 3>&1

PASS=0
FAIL=0
WARN=0
SKIP=0

say() {
  printf '%s\n' "$*" | tee -a "$REPORT" >&3
}

mark_skip() {
  SKIP=$((SKIP + 1))
  say "SKIP: $*"
}

mark_warn() {
  WARN=$((WARN + 1))
  say "WARN: $*"
}

check() {
  local label="$1"
  shift
  local start status

  start="$(wc -l < "$REPORT")"

  printf '\n[TESTE] %s\n' "$label" >&3

  if "$@" >>"$REPORT" 2>&1; then
    PASS=$((PASS + 1))
    say "PASS: $label"
  else
    status=$?
    FAIL=$((FAIL + 1))
    say "FAIL: $label (código $status)"

    # Mostra somente as linhas novas desta verificação.
    sed -n "$((start + 1)),\$p" "$REPORT" |
      tail -n 18 >&3
  fi
}

# ------------------------------------------------
# Pré-requisitos e acesso ao Docker
# ------------------------------------------------

if [[ ! -f infra/docker-compose.yml ]]; then
  say "ERRO: infra/docker-compose.yml não encontrado."
  say "Diretório detectado: $ROOT"
  exit 2
fi

if [[ ! -f infra/.env ]]; then
  say "ERRO: infra/.env não encontrado."
  say "Crie/configure o arquivo conforme infra/.env.example."
  exit 2
fi

if ! command -v python3 >/dev/null 2>&1; then
  say "ERRO: python3 não encontrado."
  exit 2
fi

if docker info >/dev/null 2>&1; then
  DOCKER=(docker)
elif command -v sudo >/dev/null 2>&1; then
  say "O Docker exige sudo neste ambiente."
  sudo -v || exit 2
  DOCKER=(sudo docker)

  if ! "${DOCKER[@]}" info >/dev/null 2>&1; then
    say "ERRO: não foi possível acessar o Docker Engine."
    exit 2
  fi
else
  say "ERRO: Docker inacessível e sudo indisponível."
  exit 2
fi

COMPOSE=(
  "${DOCKER[@]}" compose
  --env-file infra/.env
  -f infra/docker-compose.yml
)

TEST_COMPOSE=(
  "${DOCKER[@]}" compose
  -p "$TEST_PROJECT"
  -f infra/docker-compose.test.yml
)

say "=============================================================="
say "CJ-PROJECT — VALIDAÇÃO EXTREMA"
say "Data: $(date -Is)"
say "Raiz: $ROOT"
say "Relatório: $REPORT"
say "=============================================================="

# ------------------------------------------------
# Funções de validação
# ------------------------------------------------

repository_structure() {
  local required file
  local missing=0

  local files=(
    README.md
    .gitignore
    .github/workflows/ci.yml
    infra/docker-compose.yml
    infra/docker-compose.test.yml
    apps/frontend/server.js
    apps/gateway/nginx.conf
    apps/firewall/nginx.conf
    db/healthcheck.sh
    scripts/test-firewall.sh
    scripts/test-network.sh
    scripts/migrate-db.sh
    monitoring/prometheus/prometheus.yml
    monitoring/prometheus/alert-rules.yml
    monitoring/grafana/provisioning/datasources/datasources.yml
    monitoring/grafana/provisioning/plugins/zabbix.yml
    monitoring/zabbix/bootstrap.py
    monitoring/zabbix/agent/postgresql-bank.conf
    monitoring/zabbix/templates/template_db_postgresql_agent2.yaml
    logging/alloy/config.alloy
    logging/loki/loki-config.yml
    monitoring/alertmanager/alertmanager.yml
  )

  for file in "${files[@]}"; do
    if [[ ! -f "$file" ]]; then
      printf 'Arquivo ausente: %s\n' "$file"
      missing=1
    fi
  done

  if (( missing != 0 )); then
    return 1
  fi

  printf 'Arquivos fundamentais presentes: %s\n' "${#files[@]}"
}

repository_git_check() {
  if ! command -v git >/dev/null 2>&1 ||
     ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Este diretório não contém metadados Git."
    return 2
  fi

  printf 'Branch: '
  git branch --show-current
  printf 'Commit atual: '
  git log -1 --format='%h %s'
  printf 'Arquivos rastreados: '
  git ls-files | wc -l
  printf 'Diferenças de whitespace no working tree:\n'
  git diff --check
  git diff --cached --check
  printf 'Status local:\n'
  git status --short
}
environment_check() {
  python3 - <<'PY'
from pathlib import Path
import os
import stat
import sys

path = Path("infra/.env")
required = [
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_DB",
    "DB_APP_PASSWORD",
    "JWT_SECRET",
    "GRAFANA_ADMIN_USER",
    "GRAFANA_ADMIN_PASSWORD",
    "ZABBIX_DB_PASSWORD",
    "ZABBIX_ADMIN_PASSWORD",
    "ZABBIX_GRAFANA_PASSWORD",
    "ZABBIX_PG_MONITOR_PASSWORD",
]

values = {}
duplicates = []
for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
    line = raw.strip()
    if not line or line.startswith("#"):
        continue
    if line.startswith("export "):
        line = line[7:].lstrip()
    if "=" not in line:
        continue
    key, value = line.split("=", 1)
    key = key.strip()
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        value = value[1:-1]
    if key in values:
        duplicates.append(key)
    values[key] = value

errors = []
for key in required:
    if not values.get(key, "").strip():
        errors.append(f"{key}: ausente ou vazia")

if len(values.get("JWT_SECRET", "")) < 32:
    errors.append("JWT_SECRET: deve ter pelo menos 32 caracteres")

zabbix_keys = [
    "ZABBIX_DB_PASSWORD",
    "ZABBIX_ADMIN_PASSWORD",
    "ZABBIX_GRAFANA_PASSWORD",
    "ZABBIX_PG_MONITOR_PASSWORD",
]
for key in zabbix_keys:
    if len(values.get(key, "")) < 32:
        errors.append(f"{key}: deve ter pelo menos 32 caracteres")

present = [values[k] for k in zabbix_keys if values.get(k)]
if len(set(present)) != len(present):
    errors.append("Os quatro segredos Zabbix não são todos diferentes")

if duplicates:
    errors.append("Chaves duplicadas no .env: " + ", ".join(sorted(set(duplicates))))

mode = stat.S_IMODE(path.stat().st_mode)
print(f"Permissões atuais do .env: {oct(mode)}")
if mode & 0o077:
    errors.append("infra/.env permite leitura/escrita por grupo ou outros; use chmod 600")

if errors:
    for item in errors:
        print("ERRO:", item)
    sys.exit(1)

print(f"PASS: {len(required)} variáveis obrigatórias preenchidas.")
print("PASS: formato e exclusividade dos segredos Zabbix.")
print("PASS: nenhum valor de segredo foi exibido.")
PY
}

env_git_safety() {
  if command -v git >/dev/null 2>&1 &&
     git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    if git ls-files --error-unmatch infra/.env >/dev/null 2>&1; then
      echo "ERRO: infra/.env está versionado no Git."
      return 1
    fi
    if ! git check-ignore -q infra/.env; then
      echo "ERRO: infra/.env não está protegido pelo .gitignore."
      return 1
    fi
  else
    if [[ ! -f .gitignore ]] ||
       ! grep -Eq '(^|/)\.env([/[:space:]]|$)|infra/\.env' .gitignore; then
      echo "ERRO: não foi encontrada regra para .env no .gitignore."
      return 1
    fi
    echo "ZIP sem .git: regra do .gitignore verificada; o índice Git não está disponível."
  fi
  echo "PASS: infra/.env está protegido contra inclusão acidental."
}
secret_scan() {
  python3 - <<'PY'
import re
import sys
from pathlib import Path

excluded = {".git", "node_modules", "__pycache__", ".venv", "venv"}
files = []
for path in Path(".").rglob("*"):
    if not path.is_file() or any(part in excluded for part in path.parts):
        continue
    if path.as_posix() == "infra/.env":
        continue
    files.append(path)

patterns = [
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(rb"\bgithub_pat_[A-Za-z0-9_]{40,}\b"),
    re.compile(rb"\bsk_live_[A-Za-z0-9]{16,}\b"),
]
findings = []
for path in files:
    try:
        data = path.read_bytes()
    except OSError:
        continue
    if b"\0" in data[:4096]:
        continue
    if any(pattern.search(data) for pattern in patterns):
        findings.append(path.as_posix())

if findings:
    print("Possíveis segredos de alta confiança encontrados:")
    for filename in sorted(set(findings)):
        print("  ", filename)
    sys.exit(1)

print(f"PASS: {len(files)} arquivos locais examinados.")
print("Nenhum padrão de segredo de alta confiança encontrado.")
print("Nota: esta verificação não substitui um scanner dedicado de segredos.")
PY
}
compose_config_check() {
  "${COMPOSE[@]}" config --quiet
}

shell_syntax_check() {
  local file
  local bad=0

  while IFS= read -r -d '' file; do
    if ! bash -n "$file"; then
      printf 'Erro de sintaxe shell: %s\n' "$file"
      bad=1
    fi
  done < <(find . -type f -name '*.sh' \
    -not -path './.git/*' -not -path '*/node_modules/*' \
    -not -path '*/.venv/*' -print0)

  (( bad == 0 ))
}
javascript_syntax_check() {
  local image="node:24.21.0-alpine3.24"

  # Node belongs to the frontend runtime image; the host does not need Node.js.
  # Source is mounted read-only and the check container receives no network.
  "${DOCKER[@]}" run --rm --network none \
    -v "$ROOT:/workspace:ro" -w /workspace --entrypoint sh "$image" -ec '
      find apps -type f -name "*.js" -not -path "*/node_modules/*" -print > /tmp/jsfiles
      count=0
      while IFS= read -r file; do
        [ -n "$file" ] || continue
        node --check "$file"
        count=$((count + 1))
      done < /tmp/jsfiles
      echo "Arquivos JavaScript verificados no container Node: $count"
      if [ -f scripts/test-frontend-integration.cjs ]; then
        node scripts/test-frontend-integration.cjs
      fi
    '
}
python_syntax_check() {
  python3 - <<'PY'
from pathlib import Path
import sys

excluded = {".git", "node_modules", "__pycache__", ".venv", "venv"}
paths = sorted(
    p for p in Path(".").rglob("*.py")
    if p.is_file() and not any(part in excluded for part in p.parts)
)
errors = []
for path in paths:
    try:
        compile(path.read_text(encoding="utf-8"), str(path), "exec")
    except Exception as exc:
        errors.append((path, exc))
for path, exc in errors:
    print(f"ERRO: {path}: {exc}")
print(f"Arquivos Python examinados: {len(paths)}")
sys.exit(bool(errors))
PY
}
yaml_syntax_check() {
  python3 - <<'PY'
from pathlib import Path
import sys
try:
    import yaml
except ImportError:
    print("PyYAML não está instalado no host.")
    sys.exit(2)

excluded = {".git", "node_modules", "__pycache__", ".venv", "venv"}
paths = sorted(
    p for p in Path(".").rglob("*")
    if p.is_file() and p.suffix in {".yaml", ".yml"}
    and not any(part in excluded for part in p.parts)
)
errors = []
for path in paths:
    try:
        with path.open(encoding="utf-8") as stream:
            docs = list(yaml.safe_load_all(stream))
        if not docs:
            errors.append((path, "nenhum documento YAML"))
    except Exception as exc:
        errors.append((path, str(exc)))
for path, error in errors:
    print(f"ERRO YAML: {path}: {error}")
print(f"Arquivos YAML examinados: {len(paths)}")
sys.exit(bool(errors))
PY
}
ruff_check() {
  if ! command -v ruff >/dev/null 2>&1; then
    echo "Ruff não instalado no host."
    return 2
  fi

  ruff check apps/backend --select F,ASYNC --ignore ASYNC109
}

nginx_config_check() {
  local image="nginx:1.30.6-alpine3.24-slim"

  "${DOCKER[@]}" image inspect "$image" >/dev/null

  "${DOCKER[@]}" run --rm --pull=never --network none \
    -v "$ROOT/apps/firewall/nginx.conf:/etc/nginx/nginx.conf:ro" \
    --entrypoint nginx "$image" -t

  "${DOCKER[@]}" run --rm --pull=never --network none \
    -v "$ROOT/apps/gateway/nginx.conf:/etc/nginx/nginx.conf:ro" \
    --entrypoint nginx "$image" -t
}

alloy_config_check() {
  local image="grafana/alloy:v1.21.2"

  "${DOCKER[@]}" image inspect "$image" >/dev/null

  "${DOCKER[@]}" run --rm --pull=never --network none \
    -v "$ROOT/logging/alloy/config.alloy:/etc/alloy/config.alloy:ro" \
    "$image" validate /etc/alloy/config.alloy
}

container_state_check() {
  local services service ids id info state exitcode health running count expected
  local one_shot optional bad=0

  services="$("${COMPOSE[@]}" config --services)" || return 1

  while IFS= read -r service; do
    [[ -n "$service" ]] || continue

    ids="$("${COMPOSE[@]}" ps -a -q "$service" 2>>"$REPORT" | sort -u)"
    optional=0
    one_shot=0

    case "$service" in
      autoscaler)
        optional=1
        ;;
      zabbix-bootstrap|zabbix-db-monitor-setup)
        one_shot=1
        ;;
    esac

    if [[ -z "$ids" ]]; then
      if (( optional )); then
        printf 'SKIP: serviço opcional %s está desativado.\n' "$service"
        continue
      fi
      printf 'ERRO: serviço sem container: %s\n' "$service"
      bad=1
      continue
    fi

    count=0
    running=0

    while IFS= read -r id; do
      [[ -n "$id" ]] || continue
      count=$((count + 1))

      info="$("${DOCKER[@]}" inspect --format \
        '{{.State.Status}}|{{.State.ExitCode}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
        "$id" 2>>"$REPORT")" || {
          bad=1
          continue
        }

      IFS='|' read -r state exitcode health <<<"$info"

      if [[ "$state" == "running" ]]; then
        running=$((running + 1))

        if [[ "$health" == "unhealthy" ]]; then
          printf 'ERRO: %s está running, mas unhealthy.\n' "$service"
          bad=1
        elif [[ "$health" == "starting" ]]; then
          printf 'WARN: healthcheck ainda iniciando: %s\n' "$service"
        fi
      elif [[ "$state" == "exited" && "$exitcode" == "0" && "$one_shot" == "1" ]]; then
        printf 'PASS: job único %s terminou com código 0.\n' "$service"
      else
        printf 'ERRO: %s: estado=%s código=%s saúde=%s\n' \
          "$service" "$state" "$exitcode" "$health"
        bad=1
      fi
    done <<<"$ids"

    if (( ! one_shot )); then
      if (( running == 0 )); then
        printf 'ERRO: nenhum container ativo para %s\n' "$service"
        bad=1
      fi
    fi

    expected=0
    case "$service" in
      frontend|auth-service|accounts-api|payments-service)
        expected=2
        ;;
    esac

    if (( expected > 0 && running < expected )); then
      printf 'ERRO: %s tem %s instância(s) ativa(s), esperado >= %s\n' \
        "$service" "$running" "$expected"
      bad=1
    fi

    printf 'Serviço %s: containers=%s ativos=%s\n' "$service" "$count" "$running"
  done <<<"$services"

  (( bad == 0 ))
}

host_port_security_check() {
  local ids id ports ip svc
  local bad=0

  ids="$("${COMPOSE[@]}" ps -a -q | sort -u)"
  [[ -n "$ids" ]] || {
    echo "Nenhum container Compose encontrado."
    return 1
  }

  while IFS= read -r id; do
    [[ -n "$id" ]] || continue

    svc="$("${DOCKER[@]}" inspect --format \
      '{{index .Config.Labels "com.docker.compose.service"}}' "$id")"

    ports="$("${DOCKER[@]}" inspect --format \
      '{{range $port, $bindings := .HostConfig.PortBindings}}{{range $bindings}}{{println .HostIp}}{{end}}{{end}}' \
      "$id")"

    while IFS= read -r ip; do
      [[ -n "$ip" ]] || continue
      if [[ "$ip" != "127.0.0.1" ]]; then
        printf 'ERRO: porta publicada fora do loopback: serviço=%s bind=%s\n' "$svc" "$ip"
        bad=1
      fi
    done <<<"$ports"

    case "$svc" in
      zabbix-server|zabbix-agent2)
        if [[ -n "$ports" ]]; then
          printf 'ERRO: %s não deveria publicar portas no host.\n' "$svc"
          bad=1
        fi
        ;;
    esac
  done <<<"$ids"

  if (( bad == 0 )); then
    echo "PASS: portas publicadas dos containers Compose limitadas a 127.0.0.1."
    echo "PASS: Zabbix Server e Agent 2 não publicam portas no host."
  fi

  (( bad == 0 ))
}

mount_check() {
  python3 - <<'PY'
import json
import shutil
import subprocess
import sys

docker_cmd = ["docker"]
docker_probe = subprocess.run(
    ["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
)
if docker_probe.returncode != 0:
    if shutil.which("sudo") and subprocess.run(
        ["sudo", "-n", "docker", "info"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode == 0:
        docker_cmd = ["sudo", "-n", "docker"]
    else:
        print("ERRO: Docker não acessível para verificar mounts.")
        sys.exit(1)

services = [
    ("db", "/var/lib/postgresql/data", "volume", True),
    ("prometheus", "/prometheus", "volume", True),
    ("grafana", "/var/lib/grafana", "volume", True),
    ("loki", "/loki", "volume", True),
    ("alloy", "/var/lib/alloy/data", "volume", True),
    ("zabbix-db", "/var/lib/postgresql/data", "volume", True),
    ("firewall", "/etc/nginx/nginx.conf", "bind", False),
    ("gateway", "/etc/nginx/nginx.conf", "bind", False),
    ("alloy", "/etc/alloy/config.alloy", "bind", False),
    ("zabbix-agent2",
     "/etc/zabbix/zabbix_agent2.d/plugins.d/postgresql-bank.conf",
     "bind", False),
    ("grafana", "/etc/grafana/provisioning", "bind", False),
]

errors = []
for service, destination, expected_type, expected_rw in services:
    try:
        ids_text = subprocess.check_output(
            docker_cmd + ["compose", "--env-file", "infra/.env",
                          "-f", "infra/docker-compose.yml", "ps", "-q", service],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except subprocess.CalledProcessError:
        ids_text = ""

    if not ids_text:
        # Acesso via sudo pode ser necessário; não presumimos falha de mount.
        errors.append(f"{service}: nenhum container ativo para verificar mount")
        continue

    container_id = ids_text.splitlines()[0]
    try:
        raw = subprocess.check_output(
            docker_cmd + ["inspect", "--format", "{{json .Mounts}}", container_id],
            text=True,
        )
        mounts = json.loads(raw)
    except Exception:
        errors.append(f"{service}: não foi possível inspecionar mounts")
        continue

    found = next((m for m in mounts if m.get("Destination") == destination), None)
    if not found:
        errors.append(f"{service}: mount ausente em {destination}")
        continue

    if found.get("Type") != expected_type or found.get("RW") is not expected_rw:
        errors.append(
            f"{service}: mount {destination} tem tipo/permissão inesperados"
        )
    else:
        print(f"PASS: {service} {destination} ({expected_type}, RW={expected_rw})")

if errors:
    print("Alguns mounts não puderam ser confirmados:")
    for error in errors:
        print("ERRO:", error)
    sys.exit(1)
PY
}

postgres_integrity_check() {
  "${COMPOSE[@]}" exec -T db sh -ec '
    psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
      -Atqc "SELECT current_database()" >/dev/null

    app_role="$(psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
      -Atqc "SELECT CASE WHEN EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname = '\''bank_app'\''
          AND rolcanlogin
          AND NOT rolsuper
          AND NOT rolcreatedb
          AND NOT rolcreaterole
      ) THEN 1 ELSE 0 END")"
    [ "$app_role" = "1" ] || {
      echo "bank_app ausente ou com privilégios inesperados"
      exit 1
    }

    monitor_role="$(psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
      -Atqc "SELECT CASE WHEN EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname = '\''zbx_monitor'\''
          AND rolcanlogin
          AND NOT rolsuper
          AND NOT rolcreatedb
          AND NOT rolcreaterole
          AND pg_has_role('\''zbx_monitor'\'', '\''pg_monitor'\'', '\''member'\'')
      ) THEN 1 ELSE 0 END")"
    [ "$monitor_role" = "1" ] || {
      echo "zbx_monitor ausente ou com privilégios inesperados"
      exit 1
    }

    table_count="$(psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
      -Atqc "SELECT count(*) FROM information_schema.tables
             WHERE table_schema = '\''public'\'' AND table_type = '\''BASE TABLE'\''")"

    [ "$table_count" -gt 0 ] || {
      echo "Nenhuma tabela de aplicação no schema public"
      exit 1
    }

    echo "PASS: conexão PostgreSQL, bank_app e zbx_monitor."
    echo "Tabelas no schema public: $table_count"
  '
}

zabbix_database_check() {
  "${COMPOSE[@]}" exec -T zabbix-db sh -ec \
    'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
}

run_backend_tests() {
  local rc=0

  echo "Executando testes com PostgreSQL temporário e projeto Compose isolado."

  "${TEST_COMPOSE[@]}" up \
    --build \
    --abort-on-container-exit \
    --exit-code-from backend-tests || rc=$?

  # Limpa apenas os containers e redes do projeto de teste exclusivo.
  # Não usa -v e não aponta para o banco real da aplicação.
  "${TEST_COMPOSE[@]}" down --remove-orphans >/dev/null 2>&1 || {
    echo "Aviso: a limpeza do ambiente temporário falhou."
    (( rc == 0 )) && rc=1
  }

  return "$rc"
}

test_stack_cleanup_check() {
  local leftovers
  leftovers="$("${DOCKER[@]}" ps -a \
    --filter "label=com.docker.compose.project=$TEST_PROJECT" \
    -q)"

  if [[ -n "$leftovers" ]]; then
    echo "ERRO: containers residuais do teste isolado."
    return 1
  fi

  echo "PASS: nenhum container residual do teste isolado."
}

firewall_test() {
  BASE_URL="http://127.0.0.1:8080" bash scripts/test-firewall.sh
}

network_test() {
  if [[ "${DOCKER[0]}" == "sudo" ]]; then
    sudo -n env \
      COMPOSE_FILE="infra/docker-compose.yml" \
      ENV_FILE="infra/.env" \
      BASE_URL="http://127.0.0.1:8080" \
      bash scripts/test-network.sh
  else
    COMPOSE_FILE="infra/docker-compose.yml" \
    ENV_FILE="infra/.env" \
    BASE_URL="http://127.0.0.1:8080" \
      bash scripts/test-network.sh
  fi
}

# ------------------------------------------------
# Testes HTTP e das APIs de observabilidade/Zabbix
# ------------------------------------------------

runtime_api_check() {
  python3 - <<'PY'
import base64
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

errors = 0

def report(ok, label, extra=""):
    global errors
    line = ("PASS: " if ok else "FAIL: ") + label
    if extra:
        line += " — " + extra
    print(line)
    if not ok:
        errors += 1

def env_values():
    values = {}
    for raw in Path("infra/.env").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        values[key.strip()] = value
    return values

ENV = env_values()

def request(url, method="GET", headers=None, payload=None, timeout=8):
    req = urllib.request.Request(
        url,
        data=payload,
        headers=headers or {},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except Exception as exc:
        return 0, str(exc).encode()

def http_check(label, url, expected=200, method="GET", headers=None):
    status, body = request(url, method=method, headers=headers)
    ok = status == expected
    report(ok, label, f"HTTP {status}, esperado {expected}" if not ok else f"HTTP {status}")
    return status, body

# Firewall, roteamento público e proteção de endpoints internos.
base = "http://127.0.0.1:8080"
http_check("Firewall health", base + "/firewall-health")
http_check("Rota principal/frontend", base + "/")
http_check("Métricas não expostas publicamente", base + "/metrics", 404)
http_check("Métricas da autenticação não expostas", base + "/api/auth/metrics", 404)
http_check("Arquivo .env bloqueado pela borda", base + "/.env", 404)
http_check("Método HTTP TRACE bloqueado", base + "/", 405, method="TRACE")
http_check("PUT permitido pelo firewall; autenticação exigida",
           base + "/api/accounts/security/settings", 401, method="PUT")
http_check("DELETE permitido pelo firewall; autenticação exigida",
           base + "/api/accounts/security/sessions/sessao-inexistente",
           401, method="DELETE")

# Prometheus: saúde, prontidão e todos os targets esperados.
prom = "http://127.0.0.1:9090"
http_check("Prometheus healthy", prom + "/-/healthy")
http_check("Prometheus ready", prom + "/-/ready")
status, body = request(prom + "/api/v1/targets")

expected_jobs = {
    "prometheus",
    "node-exporter",
    "cadvisor",
    "frontend",
    "auth-service",
    "accounts-api",
    "payments-service",
}

if status != 200:
    report(False, "Prometheus target inventory", f"HTTP {status}")
else:
    try:
        data = json.loads(body)
        targets = data["data"]["activeTargets"]
        by_job = {}
        for target in targets:
            by_job.setdefault(target.get("labels", {}).get("job", ""), []).append(target)

        missing = sorted(job for job in expected_jobs if not by_job.get(job))
        down = [
            f"{job}:{target.get('scrapeUrl', '?')}"
            for job, ts in by_job.items()
            for target in ts
            if target.get("health") != "up"
        ]
        report(not missing, "Prometheus contém todos os jobs esperados",
               "ausentes: " + ", ".join(missing) if missing else
               f"{len(expected_jobs)} jobs encontrados")
        report(not down, "Prometheus targets ativos",
               "; ".join(down[:5]) if down else f"{len(targets)} targets UP")
    except Exception:
        report(False, "Prometheus target inventory", "resposta JSON inválida")

# Grafana e datasources provisionados.
grafana = "http://127.0.0.1:3001"
user = ENV.get("GRAFANA_ADMIN_USER", "")
password = ENV.get("GRAFANA_ADMIN_PASSWORD", "")
basic = base64.b64encode(f"{user}:{password}".encode()).decode()
auth = {"Authorization": "Basic " + basic}

status, body = request(grafana + "/api/health", headers=auth)
grafana_ok = False
try:
    data = json.loads(body)
    grafana_ok = status == 200 and data.get("database") == "ok"
except Exception:
    pass
report(grafana_ok, "Grafana health API", f"HTTP {status}")

status, body = request(grafana + "/api/datasources", headers=auth)
expected_uids = {"prometheus", "loki", "zabbix"}
if status != 200:
    report(False, "Grafana datasources provisionados", f"HTTP {status}")
else:
    try:
        sources = json.loads(body)
        found = {item.get("uid") for item in sources}
        missing = sorted(expected_uids - found)
        report(not missing, "Datasources Prometheus/Loki/Zabbix",
               "ausentes: " + ", ".join(missing) if missing else
               f"{len(expected_uids)} datasources encontrados")
    except Exception:
        report(False, "Grafana datasources provisionados", "JSON inválido")

zabbix_health = False
status, body = request(
    grafana + "/api/datasources/uid/zabbix/health",
    headers=auth,
)
try:
    data = json.loads(body)
    zabbix_health = status == 200 and str(data.get("status", "")).upper() == "OK"
except Exception:
    pass
report(zabbix_health, "Grafana → Zabbix datasource",
       f"HTTP {status}; status OK" if zabbix_health else
       f"HTTP {status}; saúde do datasource não confirmada")

# Loki, Alertmanager, exporters.
status, body = request("http://127.0.0.1:3100/ready")
report(status == 200, "Loki ready", f"HTTP {status}")

# Emit a fresh proxy log and verify actual line streams with query_range.
request(base + "/api/auth/health")
from urllib.parse import urlencode
loki_logs_found = False
loki_status = 0
loki_endpoint = "http://127.0.0.1:3100/loki/api/v1/query_range"
for attempt in range(10):
    start_ns = int((time.time() - 900) * 1_000_000_000)
    end_ns = int(time.time() * 1_000_000_000)
    query = urlencode({
        "query": '{job="containers"}',
        "start": str(start_ns),
        "end": str(end_ns),
        "limit": "10",
    })
    loki_status, loki_body = request(loki_endpoint + "?" + query)
    try:
        loki_data = json.loads(loki_body)
        streams = loki_data.get("data", {}).get("result", [])
        loki_logs_found = (
            loki_status == 200
            and loki_data.get("status") == "success"
            and any(item.get("values") for item in streams)
        )
    except Exception:
        loki_logs_found = False
    if loki_logs_found:
        break
    time.sleep(2)
report(loki_logs_found, "Alloy -> Loki entrega logs recentes",
       f"HTTP {loki_status}; logs encontrados" if loki_logs_found else
       f"HTTP {loki_status}; nenhum log recente retornado")

status, body = request("http://127.0.0.1:9093/-/healthy")
report(status == 200, "Alertmanager healthy", f"HTTP {status}")

status, body = request("http://127.0.0.1:9100/metrics")
report(status == 200 and b"node_uname_info" in body,
       "node-exporter entrega métricas", f"HTTP {status}")

status, body = request("http://127.0.0.1:8081/metrics")
cadvisor_ok = status == 200 and (
    b"container_cpu_usage_seconds_total" in body or
    b"container_memory_working_set_bytes" in body
)
report(cadvisor_ok, "cAdvisor entrega métricas", f"HTTP {status}")

# API do Zabbix. As credenciais são lidas do .env e nunca impressas.
zabbix_url = "http://127.0.0.1:8082/api_jsonrpc.php"

def zapi(method, params=None, token=None):
    payload = json.dumps({
        "jsonrpc": "2.0",
        "method": method,
        "params": [] if params is None else params,
        "id": 1,
    }).encode()
    headers = {"Content-Type": "application/json-rpc"}
    if token:
        headers["Authorization"] = "Bearer " + token
    status, body = request(
        zabbix_url, method="POST", headers=headers, payload=payload, timeout=15
    )
    if status != 200:
        raise RuntimeError(f"Zabbix API HTTP {status}")
    data = json.loads(body)
    if "error" in data:
        raise RuntimeError(
            "Zabbix API retornou erro em " + method + ": " +
            str(data["error"].get("message", "erro"))[:120]
        )
    return data.get("result")

try:
    version = zapi("apiinfo.version", [], token=None)
    report(bool(version), "Zabbix JSON-RPC API",
           "versão " + str(version) if version else "versão ausente")

    token = zapi("user.login", {
        "username": "Admin",
        "password": ENV.get("ZABBIX_ADMIN_PASSWORD", ""),
    })

    host = zapi("host.get", {
        "output": ["hostid", "host", "name", "status"],
        "filter": {"host": ["bank-db-postgresql"]},
        "selectParentTemplates": ["templateid", "host", "name"],
    }, token=token)

    host_ok = bool(host) and host[0].get("status") == "0"
    host_id = host[0]["hostid"] if host else None
    templates = host[0].get("parentTemplates", []) if host else []
    template_names = {t.get("host") for t in templates}
    template_ok = "PostgreSQL by Zabbix agent 2" in template_names

    report(host_ok, "Host Banco Aurora - PostgreSQL",
           "habilitado" if host_ok else "host ausente ou desabilitado")
    report(template_ok, "Template oficial PostgreSQL by Zabbix agent 2",
           "associado" if template_ok else "associação do template não confirmada")

    users = zapi("user.get", {
        "output": ["userid", "username"],
        "filter": {"username": ["grafana_reader"]},
    }, token=token)
    reader_ok = bool(users)
    report(reader_ok, "Usuário read-only grafana_reader no Zabbix",
           "encontrado" if reader_ok else "usuário ausente")

    if host_id:
        items = zapi("item.get", {
            "output": [
                "itemid", "name", "key_", "lastvalue",
                "lastclock", "state", "status", "error",
            ],
            "hostids": [host_id],
            "filter": {"status": "0"},
        }, token=token)

        report(bool(items), "Itens de monitoramento associados ao host",
               f"{len(items)} itens habilitados" if items else "nenhum item retornado")

        now = int(time.time())
        fresh = [
            item for item in items
            if int(item.get("lastclock") or 0) >= now - 300
            and str(item.get("state", "0")) == "0"
            and item.get("lastvalue") not in (None, "")
        ]

        if fresh:
            report(True, "Coleta recente de métricas PostgreSQL",
                   f"{len(fresh)} itens com valor nos últimos 5 minutos")
        else:
            print("WARN: nenhum item com valor recente nos últimos 5 minutos.")
            print("WARN: confira a coleta do Agent 2 e aguarde alguns intervalos.")
except Exception as exc:
    report(False, "Autenticação/consulta à API Zabbix",
           str(exc)[:180])

if errors:
    print(f"Falhas nos testes de endpoints/API: {errors}")
    raise SystemExit(1)

print("PASS: todos os testes HTTP/API obrigatórios foram concluídos.")
PY
}

# ------------------------------------------------
# Redes e containers extras
# ------------------------------------------------

network_security_inventory() {
  echo "Redes Compose:"
  "${DOCKER[@]}" network ls \
    --filter label=com.docker.compose.project \
    --format '{{.Name}} {{.Driver}}'

  echo
  echo "Containers Compose:"
  "${COMPOSE[@]}" ps -a

  echo
  echo "Uso de disco Docker:"
  "${DOCKER[@]}" system df
}

# ------------------------------------------------
# Execução
# ------------------------------------------------

check "Estrutura fundamental do repositório" repository_structure
if command -v git >/dev/null 2>&1 && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  check "Integridade Git e whitespace" repository_git_check
else
  mark_skip "ZIP sem metadados .git: branch, commit e whitespace Git não podem ser inspecionados."
fi
check "Variáveis obrigatórias" environment_check
check "Proteção do arquivo .env" env_git_safety
check "Scanner básico de segredos em arquivos locais" secret_scan

check "Configuração Docker Compose" compose_config_check

check "Sintaxe de todos os scripts Shell" shell_syntax_check
check "Sintaxe JavaScript e contratos do frontend em container Node" javascript_syntax_check

check "Sintaxe Python de todos os arquivos do projeto" python_syntax_check

if python3 -c 'import yaml' >/dev/null 2>&1; then
  check "Parse de todos os arquivos YAML versionados" yaml_syntax_check
else
  mark_skip "PyYAML não instalado; YAML ainda é parcialmente validado pelo Compose."
fi

if command -v ruff >/dev/null 2>&1; then
  check "Ruff: verificações F e ASYNC do backend" ruff_check
else
  mark_skip "Ruff ausente; análise Ruff não executada no host."
fi

check "Nginx: sintaxe do firewall e gateway" nginx_config_check
check "Grafana Alloy: validação de configuração" alloy_config_check

check "Estado/saúde de todos os serviços Compose" container_state_check
check "Todas as portas de host limitadas ao loopback" host_port_security_check
check "Persistência de dados e mounts de configuração read-only" mount_check

check "PostgreSQL da aplicação e privilégios bank_app/zbx_monitor" postgres_integrity_check
check "PostgreSQL interno do Zabbix responde" zabbix_database_check

check "Firewall: métodos, rotas e bloqueio de métricas" firewall_test
check "Redes Docker, isolamento, rotas internas e DNS" network_test
check "Endpoints HTTP, exporters, Prometheus, Grafana e Zabbix" runtime_api_check

check "Testes automatizados do backend em banco temporário" run_backend_tests
check "Limpeza do ambiente temporário de testes" test_stack_cleanup_check

# Build de imagens próprias: valida Dockerfiles e código sem recriar containers ativos.
check "Build das imagens definidas no Compose" "${COMPOSE[@]}" build

check "Inventário final de redes/containers/uso de disco" network_security_inventory

# ------------------------------------------------
# Resultado
# ------------------------------------------------

say ""
say "=============================================================="
say "RESULTADO FINAL — CJ-PROJECT"
say "PASS: $PASS"
say "FAIL: $FAIL"
say "WARN: $WARN"
say "SKIP: $SKIP"
say "Relatório completo: $REPORT"
say "=============================================================="

if (( FAIL > 0 )); then
  say "RESULTADO: EXISTEM FALHAS — consulte o relatório."
  exit 1
fi

if (( WARN > 0 || SKIP > 0 )); then
  say "RESULTADO: TESTES OBRIGATÓRIOS PASSARAM, MAS HÁ AVISOS/TESTES OMITIDOS."
  exit 0
fi

say "RESULTADO: TODOS OS TESTES EXECUTADOS PASSARAM."
exit 0
