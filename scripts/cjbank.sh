#!/usr/bin/env bash
# CJ Bank academic simulation. Orchestration only; workloads run in containers.
# No implicit pull, push, prune, down -v, host package installation or public tunnel.
set -Eeuo pipefail
umask 077
ROOT=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
cd "$ROOT"
GITDIR=$(git rev-parse --absolute-git-dir)
STATE="$GITDIR/cjbank-ops"
[[ ! -L "$STATE" ]] || exit 1
mkdir -p -m 700 "$STATE"
die(){ printf 'FAIL: %s\n' "$*" >&2; exit 1; }
note(){ printf '%s\n' "$*"; }
[[ -f infra/docker-compose.yml ]] || die 'clone CJ-PROJECT esperado'
docker info >/dev/null 2>&1 || die 'Docker indisponivel ao usuario'
docker compose version >/dev/null
PY=python:3.12-slim
NGINX=nginx:1.30.6-alpine3.24-slim
cached(){ docker image inspect "$1" >/dev/null 2>&1 || die "imagem local ausente: $1 (nenhum pull automatico)"; }
py(){ cached "$PY"; docker run --rm -i --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --entrypoint python "$PY" "$@"; }
dc(){ env -i PATH="$PATH" HOME="$HOME" docker compose "$@"; }
main_dc(){
  [[ -f infra/.env && ! -L infra/.env ]] || die 'infra/.env ausente/invalido'
  local -a persistence=() freshness=()
  if [[ -s "$STATE/freshness.active" && ! -L "$STATE/freshness.active" ]]; then
    freshness=(-f "$ROOT/infra/docker-compose.freshness.yml")
  fi
  if [[ -s "$STATE/persistence.active" && ! -L "$STATE/persistence.active" ]]; then
    persistence=(-f "$ROOT/infra/docker-compose.persistence.yml")
  fi
  dc --env-file "$ROOT/infra/.env" -f "$ROOT/infra/docker-compose.yml" -f "$ROOT/infra/docker-compose.https.yml" -f "$ROOT/infra/docker-compose.security.yml" -f "$ROOT/infra/docker-compose.pqc.yml" -f "$ROOT/infra/docker-compose.runtime.yml" "${persistence[@]}" "${freshness[@]}" --profile https "$@"
}

obs_dc(){
  main_dc -f "$ROOT/infra/docker-compose.observability.yml" --profile identity-shadow "$@"
}
obs_project(){
  main_dc config --format json | py -c 'import json,sys; print(json.load(sys.stdin)["name"])'
}
obs_shadow_check(){
  local p="$1" id="$2"
  docker ps --filter "label=com.docker.compose.project=$p" --no-trunc --format '{{.ID}} {{.Names}}' |
    docker exec -i "$id" python /collector/identity-shadow.py check "$p"
}


# The legacy timer belongs to the current user. Only this explicit migration
# may stop it; a failed cutover must not leave two textfile writers running.
IDENTITY_TIMER=cjbank-container-identity.timer
IDENTITY_SERVICE=cjbank-container-identity.service
obs_live_dc(){
  [[ -f "$STATE/identity-runtime.env" && ! -L "$STATE/identity-runtime.env" ]] || die 'execute obs-live-preflight'
  obs_dc --env-file "$STATE/identity-runtime.env" -f "$ROOT/infra/docker-compose.identity-live.yml" "$@"
}
obs_live_mode(){
  local id
  id=$(obs_dc ps -aq identity-shadow)
  [[ -n "$id" ]] || return 1
  docker inspect "$id" --format '{{range .Mounts}}{{println .Destination}}{{end}}' | grep -Fxq /metrics
}
obs_live_preflight(){
  cached "$PY"
  [[ $(id -u) != 0 ]] || die 'execute como usuario normal'
  local exporter source path tmp project
  project=$(obs_project)
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  path="$ROOT/infra/.autoscaler-metrics"
  [[ -d "$path" && ! -L "$path" && $(realpath -e "$path") == "$path" ]] || die 'diretorio de metricas invalido'
  exporter=$(main_dc ps -q node-exporter)
  [[ -n "$exporter" ]] || die 'node-exporter nao iniciado'
  source=$(docker inspect "$exporter" --format '{{range .Mounts}}{{if eq .Destination "/var/lib/node_exporter/textfile"}}{{.Source}}{{end}}{{end}}')
  [[ "$source" == "$path" ]] || die 'mount real do node-exporter diverge do repositorio'
  docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --mount "type=bind,source=$path,target=/metrics" --entrypoint python "$PY" -c '
import os,pathlib,tempfile
p=pathlib.Path("/metrics/container-identity.prom")
assert not p.is_symlink() and (not p.exists() or p.is_file())
fd,name=tempfile.mkstemp(prefix=".identity-permission-",suffix=".tmp",dir=p.parent)
try:
    with os.fdopen(fd,"w") as f: f.write("permission probe\n")
finally:
    os.unlink(name)
print("PASS: permissao real de escrita, nenhum arquivo .prom alterado")'
  [[ ! -L "$STATE/identity-runtime.env" ]] || die 'env local invalido'
  tmp=$(mktemp "$STATE/identity-env-XXXXXXXX")
  printf 'CJ_IDENTITY_UID=%s\nCJ_IDENTITY_GID=%s\n' "$(id -u)" "$(id -g)" > "$tmp"
  mv -f "$tmp" "$STATE/identity-runtime.env"
  obs_live_dc config --format json | py -c '
import json,sys
c=json.load(sys.stdin); s=c["services"]["identity-shadow"]
assert s["command"][-2:]==["publish",c["name"]]
assert s["read_only"] and s["user"]!="0:0" and "ALL" in s["cap_drop"]
assert not s.get("privileged") and not s.get("ports")
v={x["target"]:x for x in s["volumes"]}
assert set(v)=={"/collector/identity-shadow.py","/collector/observability-probe.py","/metrics"}
assert all(v[k]["read_only"] for k in v if k!="/metrics")
assert not v["/metrics"].get("read_only") and v["/metrics"]["source"]==sys.argv[1]
print("PASS: overlay de publicacao validado, sem socket, portas ou arquivos secretos")' "$path"
}
obs_live_wait(){
  local p="$1" id="$2" prev=0 good=0 seq result='' i
  for i in {1..40}; do
    if result=$(docker ps --filter "label=com.docker.compose.project=$p" --no-trunc --format '{{.ID}} {{.Names}}' |
      docker exec -i "$id" python /collector/identity-shadow.py check-live "$p" 2>&1); then
      seq=$(printf '%s\n' "$result" | awk '/^shadow sequence:/ {print $3}')
      if [[ "$seq" =~ ^[0-9]+$ ]] && (( seq > prev )); then
        printf '%s\n' "$result"
        prev=$seq; good=$((good+1))
        if (( good>=2 )); then
          note 'PASS: dois snapshots live distintos efetivamente coletados pelo Prometheus'
          return 0
        fi
      fi
    fi
    # A new file may precede the next Prometheus scrape. Count only distinct
    # confirmed snapshots, without treating scrape propagation as a regression.
    sleep 5
  done
  printf '%s\n' "$result"
  docker logs --tail 15 "$id" >&2 || true
  return 1
}
obs_restore_timer(){
  # Stop the new writer first. Never resume the old writer if stopping fails.
  obs_live_dc stop identity-shadow || { note 'CRITICAL: coletor nao parou; nao reativar timer concorrente'; return 1; }
  systemctl --user enable --now "$IDENTITY_TIMER" || return 1
  systemctl --user start "$IDENTITY_SERVICE" || return 1
  note 'PASS: timer anterior reativado; conferir snapshot com obs-probe'
}

advisor_run(){
  local network="$1"; shift
  local -a metrics_mount=()
  if [[ "$1" == publish ]]; then
    metrics_mount=(--mount "type=bind,source=$ROOT/infra/.autoscaler-metrics,target=/metrics")
  fi
  cached "$PY"
  docker run --rm -i --pull never --network "$network" "${metrics_mount[@]}" --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --memory 128m --pids-limit 32 -e PYTHONDONTWRITEBYTECODE=1 --mount "type=bind,source=$ROOT/scripts/autoscale-local.py,target=/policy/autoscale-local.py,readonly" --mount "type=bind,source=$ROOT/scripts/consolidation/autoscale-advisor.py,target=/policy/advisor.py,readonly" --entrypoint python "$PY" /policy/advisor.py "$@"
}

runtime_dc(){
  main_dc --profile mobile "$@"
}
runtime_plan(){
  runtime_dc config --quiet
  runtime_dc -f "$ROOT/infra/docker-compose.mobile-web.yml" config --quiet
  runtime_dc config --format json | py -c '
import json,sys,urllib.parse
s=json.load(sys.stdin)["services"]
g=s["grafana"]; m=s["mobile"]; e=m["environment"]
assert str(g["user"])=="472" and g["read_only"] and not g.get("privileged")
assert any(v.get("type")=="volume" and v.get("source")=="grafana_data" and v.get("target")=="/var/lib/grafana" for v in g["volumes"])
assert not m.get("volumes"),"mobile must use image contents"
assert e["CJ_MOBILE_TUNNEL"]==e["CJ_MOBILE_CLOUDFLARE"]=="0"
assert not e["EXPO_TOKEN"] and not e["EXPO_PACKAGER_PROXY_URL"]
assert e["EXPO_OFFLINE"]=="1"
url=urllib.parse.urlsplit(e["EXPO_PUBLIC_API_URL"])
assert url.scheme=="https" and url.hostname=="localhost" and not url.username and not url.password
assert len(m["ports"])==1 and m["ports"][0]["host_ip"]=="127.0.0.1" and int(m["ports"][0]["published"])==8081
assert "cloudflared" not in s and "cloudflared-metro" not in s
print("PASS: Compose permanente, Grafana volume preservado, Metro loopback, sem tunnel ou stub nativo")'
  local id
  id=$(main_dc ps -q grafana)
  if [[ -n "$id" ]]; then
    # Compare resolved variables with active container, never emit values.
    { runtime_dc config --format json; docker inspect "$id"; } | py -c '
import json,sys
raw=sys.stdin.read(); dec=json.JSONDecoder()
config,end=dec.raw_decode(raw.lstrip())
actual=dec.raw_decode(raw.lstrip()[end:].lstrip())[0][0]
desired=config["services"]["grafana"]
active=dict(x.split("=",1) for x in actual["Config"]["Env"] if "=" in x)
diff=[k for k,v in desired["environment"].items() if active.get(k)!=str(v)]
print("Grafana: variaveis diferentes (somente nomes):",", ".join(sorted(diff)) or "nenhuma")
print("Grafana: usuario atual:",actual["Config"]["User"])
print("Grafana: memoria atual:",actual["HostConfig"]["Memory"])
assert not actual["HostConfig"]["Privileged"]
if diff: print("REVIEW: nao recriar Grafana antes de revisar divergencias")
'
    docker exec "$id" sh -ec 'test -d /var/lib/grafana/plugins/alexanderzobnin-zabbix-app || test -d /usr/share/grafana/plugins/alexanderzobnin-zabbix-app' &&
      note 'PASS: diretorio plugin Zabbix presente (versao e API ainda requerem teste)' ||
      note 'REVIEW: plugin Zabbix nao localizado nos caminhos comuns'
  else note 'INFO: Grafana nao iniciado'; fi
  note 'PASS: verificacao declarativa; nenhum container recriado'
}
new_env(){
  py -c 'import secrets,sys
v={k:secrets.token_hex(32) for k in "MARIADB_ROOT_PASSWORD DB_APP_PASSWORD JWT_SECRET GRAFANA_ADMIN_PASSWORD ZABBIX_DB_PASSWORD ZABBIX_ADMIN_PASSWORD ZABBIX_GRAFANA_PASSWORD ZABBIX_MARIADB_MONITOR_PASSWORD MFA_ENCRYPTION_KEY PQC_RECEIPT_SEED".split()}
v.update(COMPOSE_PROJECT_NAME=sys.argv[1],MARIADB_DATABASE="banco_aurora",GRAFANA_ADMIN_USER="admin",POSTGRES_DB="zabbix",POSTGRES_USER="zabbix",PQC_RECEIPT_ENABLED="true",PORTAL_BASE_URL="https://localhost:8443",EXPO_PUBLIC_API_URL="https://localhost:8443",GOOGLE_CALLBACK_URL="",API_BIND_ADDRESS="127.0.0.1",HTTPS_BIND_ADDRESS="127.0.0.1",HTTPS_PORT="8443",MOBILE_DEV_BIND_ADDRESS="127.0.0.1",FRONTEND_REPLICAS="1",AUTH_REPLICAS="1",ACCOUNTS_REPLICAS="1",PAYMENTS_REPLICAS="1")
v.update({k:"" for k in "SMTP_HOST SMTP_USERNAME SMTP_PASSWORD SMTP_FROM_EMAIL GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET SMS_PROVIDER_URL SMS_PROVIDER_TOKEN EXPO_TOKEN".split()})
for k,value in sorted(v.items()): print(k+"="+value)' "$1"
}
lab_prepare(){
  local mode="$1"
  local p="cjbank-lab-$(date +%Y%m%d%H%M%S)-$(printf '%05d' "$RANDOM")"
  local d="$STATE/$p"
  mkdir -m 700 "$d"
  new_env "$p" > "$d/lab.env"
  # Resolve solely against synthetic environment; no main .env imported.
  dc -p "$p" --env-file "$d/lab.env" -f "$ROOT/infra/docker-compose.yml" -f "$ROOT/infra/docker-compose.security.yml" config --format json 2>"$d/resolve.log" |
    py -c '
import json,sys,pathlib
root=pathlib.Path(sys.argv[1]); project=sys.argv[2]
src=json.load(sys.stdin)["services"]
builds={"db":("db","Dockerfile"),"frontend":("apps/frontend","Dockerfile"),"auth-service":("apps/backend","auth-service/Dockerfile"),"accounts-api":("apps/backend","accounts-api/Dockerfile"),"payments-service":("apps/backend","payments-service/Dockerfile"),"load-generator":("apps/load-generator","Dockerfile")}
nets={"db":["data_net"],"frontend":["bank_net"],"auth-service":["bank_net","data_net"],"accounts-api":["bank_net","data_net"],"payments-service":["bank_net"],"gateway":["edge_net","bank_net","nginx_metrics_net"],"gateway-standby":["edge_net","bank_net","nginx_metrics_net"],"firewall":["edge_net","client_net","nginx_metrics_net"],"load-generator":["client_net"]}
envkeys={"db":"MARIADB_ROOT_PASSWORD MARIADB_DATABASE DB_APP_PASSWORD ZABBIX_MARIADB_MONITOR_PASSWORD","frontend":"PORT","auth-service":"PORT MAX_INFLIGHT_REQUESTS JWT_SECRET JWT_EXPIRES_IN EMAIL_SIGNUP_REQUIRED SMTP_HOST SMTP_PORT SMTP_USERNAME SMTP_PASSWORD SMTP_FROM_EMAIL SMTP_SECURITY GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET GOOGLE_CALLBACK_URL PORTAL_BASE_URL DB_HOST DB_POOL_MAX_SIZE DB_POOL_WAIT_SECONDS DB_PORT DB_USER DB_PASSWORD DB_NAME MFA_ENCRYPTION_KEY SMS_PROVIDER_URL SMS_PROVIDER_TOKEN","accounts-api":"PORT MAX_INFLIGHT_REQUESTS SCHEDULE_BATCH_SIZE SCHEDULE_POLL_SECONDS JWT_SECRET PQC_RECEIPT_ENABLED PQC_RECEIPT_SEED BILLERS_ACCOUNT_NUMBER DB_HOST DB_POOL_MAX_SIZE DB_POOL_WAIT_SECONDS DB_PORT DB_USER DB_PASSWORD DB_NAME MFA_ENCRYPTION_KEY SMS_PROVIDER_URL SMS_PROVIDER_TOKEN","payments-service":"PORT MAX_INFLIGHT_REQUESTS ACCOUNTS_API_URL BILLERS_ACCOUNT_NUMBER","load-generator":"GATEWAY_URL REQUEST_INTERVAL_MS"}
out={}
for n,net in nets.items():
    s=src[n]; e=s.get("environment",{})
    if not set(e)<=set(envkeys.get(n,"").split()): raise SystemExit("variaveis novas exigem revisao: "+n)
    e=dict(e)
    if n in ("auth-service","accounts-api"):
        if e.get("DB_HOST")!="db" or e.get("DB_NAME")!="banco_aurora": raise SystemExit("banco fora do lab")
        for k in e:
            if k.startswith(("SMTP_","GOOGLE_","SMS_")) and k not in ("SMTP_PORT","SMTP_SECURITY"): e[k]=""
        if n=="auth-service": e["PORTAL_BASE_URL"]="http://firewall"
        if n=="accounts-api":
            if e.get("PQC_RECEIPT_ENABLED")!="true" or not e.get("PQC_RECEIPT_SEED"): raise SystemExit("PQC nao configurado")
            e["CJBANK_DISPOSABLE_LAB"]="1"
    if n=="payments-service" and e.get("ACCOUNTS_API_URL")!="http://accounts-api:3000": raise SystemExit("API externa")
    if n=="load-generator": e.update(GATEWAY_URL="http://firewall",REQUEST_INTERVAL_MS="3000")
    t={k:s[k] for k in ("command","entrypoint","healthcheck","cpus","mem_limit","pids_limit","read_only","cap_drop","tmpfs") if k in s}
    t.update(networks=net,restart="no",security_opt=["no-new-privileges:true"],logging={"driver":"json-file","options":{"max-size":"5m","max-file":"2"}})
    if e: t["environment"]=e
    deps=s.get("depends_on",{})
    if not set(deps)<=set(nets)-{"load-generator"}: raise SystemExit("dependencia fora do lab")
    if deps: t["depends_on"]=deps
    if n in builds:
        ctx,df=builds[n]; b=s.get("build",{})
        if pathlib.Path(b.get("context",""))!=root/ctx or b.get("dockerfile","Dockerfile")!=df: raise SystemExit("build divergente: "+n)
        t.update(build={"context":str(root/ctx),"dockerfile":df},image=project+"-"+n+":local")
    else:
        if s.get("image")!="nginx:1.30.6-alpine3.24-slim": raise SystemExit("nginx divergente")
        t["image"]=s["image"]
        conf="firewall" if n=="firewall" else "gateway"
        t["volumes"]=[{"type":"bind","source":str(root/"apps"/conf/"nginx.conf"),"target":"/etc/nginx/nginx.conf","read_only":True,"bind":{"create_host_path":False}}]
    if n=="db": t["tmpfs"]=["/var/lib/mysql:rw,size=1g"]
    if n=="load-generator": t["profiles"]=["load"]
    out[n]=t
out["prometheus-lab"]={"image":"prom/prometheus:v3.13.5","profiles":["metrics"],"networks":["bank_net"],"restart":"no","read_only":True,"cap_drop":["ALL"],"security_opt":["no-new-privileges:true"],"mem_limit":"512m","cpus":0.5,"tmpfs":["/prometheus:rw,size=256m,mode=1777","/tmp:rw,size=16m"],"volumes":[{"type":"bind","source":str(root/"scripts/consolidation/prometheus-lab.yml"),"target":"/etc/prometheus/prometheus.yml","read_only":True,"bind":{"create_host_path":False}}],"command":["--config.file=/etc/prometheus/prometheus.yml","--storage.tsdb.path=/prometheus","--storage.tsdb.retention.time=1h"]}
print(json.dumps({"name":project,"services":out,"networks":{n:{"driver":"bridge","internal":True} for ns in nets.values() for n in ns}},indent=2))
' "$ROOT" "$p" > "$d/compose.json"
  dc -p "$p" --env-file "$d/lab.env" -f "$d/compose.json" --profile load --profile metrics config --quiet
  printf '%s\n' "$p" > "$STATE/last-lab"
  note "PASS: lab preparado $p; sem portas, volumes compartilhados ou redes externas"
  prepared_lab="$p"
  [[ "$mode" == prepare ]] && return 0
  lab_select "$p"
  [[ -z $(docker ps -aq --filter "label=com.docker.compose.project=$p") ]] || die 'projeto ja existe'
  cached "$NGINX"
  if [[ "$mode" == cached ]]; then
    for s in db frontend auth-service accounts-api payments-service load-generator; do cached "cj-project-$s:latest"; done
    for s in db frontend auth-service accounts-api payments-service load-generator; do docker image tag "cj-project-$s:latest" "$p-$s:local"; done
  else
    # Explicit build may access package registries; not a hermetic offline build.
    lab --profile load build
  fi
  lab up -d --no-build --pull never --wait --wait-timeout 180 db frontend auth-service accounts-api payments-service gateway gateway-standby firewall
  lab_verify
  note 'PASS: lab iniciado; imagens cached nao comprovam build do HEAD'
}
lab_select(){
  P="$1"
  [[ "$P" =~ ^cjbank-lab-[0-9]{14}-[0-9]{5}$ ]] || die 'nome de laboratorio invalido'
  D="$STATE/$P"
  [[ -d "$D" && ! -L "$D" && -f "$D/compose.json" && ! -L "$D/compose.json" && -f "$D/lab.env" && ! -L "$D/lab.env" ]] || die 'estado lab inexistente'
}
lab(){ dc -p "$P" --env-file "$D/lab.env" -f "$D/compose.json" "$@"; }
lab_verify(){
  local ids=()
  mapfile -t ids < <(docker ps -q --filter "label=com.docker.compose.project=$P")
  (( ${#ids[@]} >= 8 )) || die 'core incompleto'
  docker inspect "${ids[@]}" | py -c '
import json,sys
p=sys.argv[1]; rows=json.load(sys.stdin)
core={"db","frontend","auth-service","accounts-api","payments-service","gateway","gateway-standby","firewall"}
seen=set()
for r in rows:
    c=r["Config"]["Labels"]; h=r["HostConfig"]; n=c.get("com.docker.compose.service"); seen.add(n)
    assert c.get("com.docker.compose.project")==p
    assert n in core|{"load-generator","prometheus-lab"}
    assert r["State"]["Running"] and not h.get("Privileged") and not h.get("PortBindings")
    assert h.get("NetworkMode")!="host" and h.get("PidMode")!="host"
    assert all(net.startswith(p+"_") for net in r["NetworkSettings"]["Networks"])
    if n in core: assert r["State"]["Health"]["Status"]=="healthy"
    for m in r["Mounts"]:
        assert m["Type"]=="tmpfs" or (m["Type"]=="bind" and not m["RW"] and n in {"gateway","gateway-standby","firewall","prometheus-lab"})
    if n=="db": assert "/var/lib/mysql" in (h.get("Tmpfs") or {})
assert core<=seen
print("PASS: isolamento e health do core verificados")' "$P"
  lab exec -T gateway wget -q -O /dev/null http://firewall/firewall-health
  lab exec -T frontend node -e 'Promise.all(["/","/api/auth/health","/api/accounts/health","/api/payments/health"].map(async p=>{let r=await fetch("http://gateway"+p,{signal:AbortSignal.timeout(10000)});console.log(p,r.status);if(r.status!==200)throw Error("HTTP inesperado")})).catch(()=>process.exit(1))'
}
# Generate fixture hashes only in Auth (bcrypt is not an Accounts dependency).
# The generated values are streamed directly to the isolated test process.
lab_scenario(){
  local mode="$1"
  case "$mode" in pqc|mfa|cards|admin|workload) ;; *) die 'cenario invalido';; esac
  lab exec -T accounts-api python -c 'import os,asyncmy; from accounts_api.pqc import configured_signer; assert os.environ.get("CJBANK_DISPOSABLE_LAB")=="1" and os.environ.get("DB_HOST")=="db"; assert configured_signer() is not None'
  lab exec -T auth-service python -c 'import bcrypt'
  {
    lab exec -T auth-service python -c '
import bcrypt,secrets
pairs=[]
for i in range(4):
    password=secrets.token_urlsafe(32)
    pairs.append((password,bcrypt.hashpw(password.encode(),bcrypt.gensalt(10)).decode()))
print("FIXTURE_CREDENTIALS = "+repr(pairs))' || return 1
    cat scripts/consolidation/pqc-lab.py
  } | lab exec -T accounts-api python - "$mode"
}
ledger(){
  lab exec -T db sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb --protocol=socket -uroot --database="$MARIADB_DATABASE" --batch --skip-column-names' <<'SQL' | py -c 'import sys
rows=[x.rstrip("\n").split("\t") for x in sys.stdin if x.strip()]
assert len(rows)==7
for name,value in rows: print(name,value)
assert all(int(v)==0 for _,v in rows)
print("PASS: sete invariantes do ledger")'
START TRANSACTION READ ONLY;
SELECT 'negative',COUNT(*) FROM accounts WHERE balance_cents<0;
SELECT 'invalid_reserved',COUNT(*) FROM accounts WHERE blocked_balance_cents<0 OR blocked_balance_cents>balance_cents;
SELECT 'invalid_amount',COUNT(*) FROM transactions WHERE amount_cents<=0;
SELECT 'same_source_dest',COUNT(*) FROM transactions WHERE source_account_id IS NOT NULL AND source_account_id=dest_account_id;
SELECT 'orphan_source',COUNT(*) FROM transactions t LEFT JOIN accounts a ON a.id=t.source_account_id WHERE t.source_account_id IS NOT NULL AND a.id IS NULL;
SELECT 'orphan_dest',COUNT(*) FROM transactions t LEFT JOIN accounts a ON a.id=t.dest_account_id WHERE t.dest_account_id IS NOT NULL AND a.id IS NULL;
SELECT 'duplicate_idempotency',COUNT(*) FROM (SELECT source_account_id,idempotency_key FROM transactions WHERE source_account_id IS NOT NULL AND idempotency_key IS NOT NULL GROUP BY source_account_id,idempotency_key HAVING COUNT(*)>1) d;
COMMIT;
SQL
}
static_tests(){
  local node=node:22-bookworm-slim
  cached "$node"
  docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --mount "type=bind,source=$ROOT,target=/src,readonly" -w /src --entrypoint sh "$node" -ec 'node scripts/test-frontend-integration.cjs; node scripts/test-frontend-motion.cjs; node scripts/test-admin-console.cjs; node --test apps/mobile/test/*.test.cjs'
  for t in scripts/test-autoscale-local.py scripts/validate-grafana-provisioning.py; do
    docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges -e PYTHONDONTWRITEBYTECODE=1 --user "$(id -u):$(id -g)" --tmpfs /tmp:rw,size=64m --mount "type=bind,source=$ROOT,target=/src,readonly" -w /src --entrypoint python "$PY" "$t"
  done
}
# Versioned recovery implementation; definitions only.
source "$ROOT/scripts/consolidation/recovery.sh"
source "$ROOT/scripts/consolidation/persistence-migrate.sh"
source "$ROOT/scripts/consolidation/volume-backup.sh"
source "$ROOT/scripts/consolidation/volume-restore.sh"
source "$ROOT/scripts/consolidation/private-backup.sh"
source "$ROOT/scripts/consolidation/restore-service-boot.sh"
source "$ROOT/scripts/consolidation/recovery-roles.sh"
source "$ROOT/scripts/consolidation/recovery-export.sh"
source "$ROOT/scripts/consolidation/closing-observability.sh"
source "$ROOT/scripts/consolidation/finalize-feeder.sh"
source "$ROOT/scripts/consolidation/finalize-auth.sh"
source "$ROOT/scripts/consolidation/finalize-alert.sh"
source "$ROOT/scripts/consolidation/finalize-recovery.sh"
source "$ROOT/scripts/consolidation/finalize-r06-r07.sh"
source "$ROOT/scripts/consolidation/finalize-core-restore.sh"
source "$ROOT/scripts/consolidation/pqc-log-check.sh"
source "$ROOT/scripts/consolidation/portability-rehearse.sh"
source "$ROOT/scripts/consolidation/mobile-artifacts.sh"
source "$ROOT/scripts/consolidation/release-preflight.sh"

mobile_check(){
  local img="$1"
  cached "$img"
  docker run --rm --pull never --network none --cap-drop ALL --security-opt no-new-privileges -e EXPO_OFFLINE=1 -e EXPO_NO_TELEMETRY=1 --mount "type=bind,source=$ROOT,target=/src,readonly" --entrypoint sh "$img" -ec 'cd /app; npm ls --depth=0; ./node_modules/.bin/expo --version; node --test test/banking-logic.test.cjs; node --test /src/apps/mobile/test/mobile-https-contract.test.cjs; ./node_modules/.bin/expo config --type public --json >/dev/null'
  note 'PASS: dependencias e logica da imagem Mobile + contratos do checkout; nao certifica APK nem NFC fisico'
}
usage(){ cat <<'EOF'
CJ-PROJECT - scripts/cjbank.sh
  doctor                      inventario sem alterar servicos
  lab-prepare                 gera lab independente sem iniciar
  lab-cached                  cria lab com imagens locais
  lab-build                   cria lab com build do codigo (downloads podem ocorrer)
  lab-check NOME              health, isolamento, HTTP e ledger
  lab-pqc NOME                E2E Pix/recibos em lab descartavel
  lab-pqc-replicas NOME       interoperabilidade ML-DSA 3x3 (apos lab-scale)
  lab-all                     testes estaticos + lab cached + todos E2E
  lab-resume NOME             executa PQC e demais testes no lab existente
  lab-business NOME           MFA, cartoes, agendamentos e RBAC em lab descartavel
  lab-scale NOME              escala controlada 2->3 usando metricas reais (lab)
  lab-metrics NOME            inicia Prometheus dedicado (imagem local)
  lab-load NOME               carga sintetica limitada a 30 segundos
  lab-stop NOME               para somente lab; dados tmpfs serao perdidos
  static                      testes frontend, admin, mobile, autoscaler e Grafana
  backend-build               pytest isolado via Compose de teste (build explicito)
  backup                      dumps privados MariaDB e PostgreSQL
  recovery-plan               inventaria volumes reais e metodos de recuperacao
  persistence-plan            valida destinos e overlay de persistencia sem migrar
  persistence-migrate --confirm migra tres volumes com parada limitada de monitoramento
  volumes-backup-plan        valida oito volumes e espaco sem parar servicos
  volumes-backup --confirm   arquiva volumes de monitoramento com parada controlada
  volumes-restore-check PASTA testa archives em volumes descartaveis
  volumes-boot-check PASTA [VOLUME] testa boot isolado completo ou selecionado
  restore-roles-check PASTA   reconstrucao e comparacao das roles conhecidas
  recovery-export --confirm DESTINO SQL MONITOR PRIVATE cria capsula externa criptografada
  recovery-capsule-check ARQUIVO verifica capsula autenticada
  recovery-export-local --confirm SQL MONITOR PRIVATE cria capsula de teste no mesmo disco
  recovery-rehearse --confirm SQL MONITOR PRIVATE cria, verifica e reimporta capsula local
  recovery-capsule-unpack --confirm ARQUIVO [IMAGEM] importa em staging privado
  private-backup-plan         verifica configuracoes privadas sem copiar
  private-backup --confirm   cria bundle criptografado, senha interativa
  private-check PASTA        valida bundle criptografado sem extrair
  private-restore-check PASTA testa restauracao privada em tmpfs descartavel
  private-tls-check PASTA     verifica handshake TLS com CA e folha recuperadas
  portability-rehearse --confirm [--build] [--ref-local|--ref-published] ensaio clone limpo e core
  mobile-bundles [IMAGEM]     exporta Web e bundle Android offline
  mobile-native-plan [IMAGEM] gera projeto Android e valida manifesto/politicas TLS
  docs-inventory-plan         gera README/inventario candidatos sem alterar fonte
  consolidation-ci            testes estaticos em containers, sem deploy
  release-plan                inventario privado de divergencias e arquivos proibidos

  restore-check PASTA         restaura dumps em containers novos sem rede
  obs-probe                   audita identidade cAdvisor e Prometheus sem socket
  obs-audit                   audita metricas reais, targets, regras e readiness
  obs-functional              verifica API Grafana e historico real Zabbix
  obs-panel-queries           audita consultas Prometheus/Loki dos paineis
  obs-pqc-log-check --confirm testa ingestao de um log diagnostico por replica
  obs-login-metrics-check     testa inicializacao real dos contadores de login
  obs-auth-metrics-deploy --confirm implanta patch local de metricas com rollback
  obs-alert-pipeline --confirm testa Prometheus temporario -> Alertmanager -> MITRE
  autoscale-feed-timer-start --confirm agenda apenas o feeder CLI via systemd usuario
  autoscale-feed-timer-status verifica timer e dois snapshots distintos
  autoscale-feed-timer-stop --confirm para timer do projeto
  recovery-capsule-hash ARQUIVO verifica manifesto da capsula existente
  recovery-capsule-copy --confirm ARQUIVO DESTINO copia capsula para outro filesystem
  recovery-reimport-compare SQL:MONITOR:PRIVATE IMPORTADO compara os 22 arquivos
  recovery-core-check --confirm SQL testa boot de APIs com dump reimportado em lab
  r06-r07-finalize --confirm CAPSULA SQL:MONITOR:PRIVATE IMPORTADO [DESTINO] auditoria consolidada
  obs-freshness-plan          promtool syntax/fixtures sem alterar runtime
  obs-freshness-activate --confirm ativa regras com recriacao somente Prometheus
  obs-alert-delivery --confirm [--reload-config] testa entrega local e permite reload explicito
  autoscale-worker-start --confirm inicia avaliador persistente sem socket
  autoscale-feed --confirm    publica inventario minimo uma vez
  autoscale-feed-watch --confirm renova inventario no foreground
  autoscale-worker-status     status e logs do avaliador
  autoscale-worker-stop --confirm para somente o avaliador
  loki-probe                  diagnostica readiness e consultas de logs sem expor conteudo
  obs-shadow-start            inicia coletor paralelo sem substituir metricas
  obs-shadow-check            exige paridade em dois snapshots consecutivos distintos
  obs-shadow-stop             para somente coletor paralelo
  obs-live-preflight          valida montagem e permissao de publicacao
  obs-live-migrate --confirm  troca timer legado por coletor Docker
  obs-live-check              verifica duas coletas reais do coletor definitivo
  autoscale-advisor           avalia escala real em container, sem aplicar/publicar
  autoscale-publish --confirm publica snapshot dry-run completo e verifica Prometheus
  autoscale-watch --confirm   repete coleta dry-run em foreground a cada 90s
  obs-live-rollback --confirm restaura timer legado (para o coletor Docker)
  runtime-plan                compara overlays permanentes sem alterar containers
  mobile-local MODO --confirm recria somente mobile (web ou native), imagem local atual
  mobile-check [IMAGEM]       valida imagem local, sem rede
  mobile-build                constroi imagem Mobile a partir do fonte (build explicito)
  mobile-android IMAGEM       compila debug com toolchain Android local preparada
  init-env                    cria .env apenas se ausente, com segredos aleatorios
  install-build              build e inicializacao somente de stack nova
  cert-init IMAGEM            executa dev-ca.sh em imagem local com bash/openssl
  status                      status do Compose principal HTTPS/PQC
  start --confirm             inicia Compose principal usando imagens locais
  stop --confirm              para Compose principal sem remover dados
  audit                       executa auditoria de portabilidade se versionada
  report                      lista lacunas que ainda exigem homologacao
EOF
}
cmd=${1:-doctor}
case "$cmd" in
help|-h|--help) usage ;;
doctor)
  git status -sb; git log -2 --oneline
  docker compose version
  docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}' --filter label=com.docker.compose.project
  note 'Somente inventario; nao certifica funcionamento.'
  ;;
lab-prepare) lab_prepare prepare ;;
lab-cached) lab_prepare cached ;;
lab-build) lab_prepare build ;;
lab-check) lab_select "${2:?nome do lab}"; lab_verify; ledger ;;
lab-pqc)
  lab_select "${2:?nome do lab}"; lab_verify
  lab_scenario pqc
  ledger ;;

lab-scale)
  lab_select "${2:?nome do lab}"; lab_verify
  cached prom/prometheus:v3.13.5
  avail=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
  (( avail >= 1536*1024 )) || die 'memoria disponivel insuficiente para escala'
  mapfile -t existing < <(lab ps -q accounts-api)
  (( ${#existing[@]} <= 2 )) || die 'use lab novo com no maximo 2 replicas'
  lab up -d --no-deps --no-build --pull never --no-recreate --scale accounts-api=2 --wait --wait-timeout 120 accounts-api
  lab --profile metrics up -d --no-deps --no-build --pull never prometheus-lab
  scale_metric(){
    lab exec -T accounts-api python -c '
import sys,types,time
m=types.ModuleType("local_autoscaler");m.__file__="/tmp/autoscale-local.py"
exec(compile(sys.stdin.read(),m.__file__,"exec"),m.__dict__)
m.PROM="http://prometheus-lab:9090"
n=int(sys.argv[1]);mode=sys.argv[2];end=time.monotonic()+150
while time.monotonic()<end:
    try:
        scraped=m.query("count(up{job=\"accounts-api\"} == 1)")
        all_targets=m.query("count(up{job=\"accounts-api\"})")
        age=m.query("max(time()-timestamp(up{job=\"accounts-api\"}))")
        if scraped!=n or all_targets!=n or not 0<=age<=45: raise RuntimeError("descoberta incompleta")
        rps=m.workload_rps("accounts-api",n)
        sat=m.backend_saturation("accounts-api",n)
        decision=m.choose_scale(running=n,healthy=n,scraped=scraped,rps=rps,saturation=sat,maximum=3,threshold=0.05,db_budget_ok=True)
        if (mode=="scale" and not decision) or (mode=="max" and decision): raise RuntimeError("decisao inesperada")
        print("PASS: replicas",n,"rps",round(rps,4),"saturacao",round(sat,4),"scale_out",decision)
        sys.exit(0)
    except (RuntimeError,OSError,ValueError,KeyError):
        time.sleep(5)
raise SystemExit("FAIL: metricas/decisao nao convergiram")' "$1" "$2" < scripts/autoscale-local.py
  }
  scale_metric 2 ready
  # Guard actual DB pool budget; defaults must match canonical Compose.
  cap=$(lab exec -T db sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb -uroot -N -e "SELECT @@max_connections"')
  budget=$(lab config --format json | py -c 'import json,sys
s=json.load(sys.stdin)["services"]
print(int(s["auth-service"]["environment"]["DB_POOL_MAX_SIZE"])+3*int(s["accounts-api"]["environment"]["DB_POOL_MAX_SIZE"])+20)')
  (( cap >= budget )) || die 'orcamento DB insuficiente'
  lab_scenario workload
  scale_metric 2 scale
  lab up -d --no-deps --no-build --pull never --no-recreate --scale accounts-api=3 --wait --wait-timeout 120 accounts-api
  scale_metric 3 max
  lab_verify; ledger
  note 'PASS: scale-out 2->3, regra real e descoberta; limiar de laboratorio, nao benchmark'
  ;;
lab-resume)
  lab_select "${2:?nome do lab}"; lab_verify
  p="$P"
  for action in lab-check lab-pqc lab-business lab-scale lab-pqc-replicas lab-load; do
    bash "$ROOT/scripts/cjbank.sh" "$action" "$p"
  done
  note "PASS: bateria retomada concluida em $p; lab preservado para inspecao"
  ;;
lab-all)
  bash "$ROOT/scripts/cjbank.sh" static
  bash "$ROOT/scripts/cjbank.sh" lab-cached
  p=$(cat "$STATE/last-lab")
  for action in lab-check lab-pqc lab-business lab-scale lab-pqc-replicas lab-load; do
    bash "$ROOT/scripts/cjbank.sh" "$action" "$p"
  done
  note "PASS: bateria lab-all concluida em $p; lab preservado para inspecao"
  note "Pare somente este lab com: bash scripts/cjbank.sh lab-stop $p"
  ;;
lab-pqc-replicas)
  lab_select "${2:?nome do lab}"; lab_verify
  mapfile -t reps < <(lab ps -q accounts-api)
  (( ${#reps[@]} == 3 )) || die 'requer tres replicas apos lab-scale'
  samples=$(mktemp "$D/pqc-samples-XXXXXXXX")
  for id in "${reps[@]}"; do
    docker exec "$id" python -m accounts_api.pqc selftest
    docker exec "$id" python -c '
import json,os
from accounts_api.pqc import configured_signer
assert os.environ.get("CJBANK_DISPOSABLE_LAB")=="1"
s=configured_signer();assert s is not None
receipt={"id":1,"amountCents":100,"status":"success","synthetic":True}
print(json.dumps({"key":s.public_record(),"receipt":receipt,"envelope":s.attest(receipt)}))' >> "$samples"
  done
  for id in "${reps[@]}"; do
    docker exec -i "$id" python -c '
import json,sys,base64,os
from accounts_api.pqc import configured_signer,verify_attestation
from cryptography.exceptions import InvalidSignature
assert os.environ.get("CJBANK_DISPOSABLE_LAB")=="1"
rows=[json.loads(line) for line in sys.stdin]
assert len(rows)==3
key=configured_signer().public_record()
for row in rows:
    assert row["key"]==key
    e=row["envelope"]
    assert verify_attestation(e,key)["receipt"]==row["receipt"]
    altered=dict(e); body=json.loads(base64.b64decode(e["signedPayload"]))
    body["receipt"]["amountCents"]+=1
    altered["signedPayload"]=base64.b64encode(json.dumps(body).encode()).decode()
    try: verify_attestation(altered,key)
    except InvalidSignature: pass
    else: raise RuntimeError("adulteracao aceita")
print("PASS: 3 assinaturas verificadas e 3 adulteracoes rejeitadas na replica")' < "$samples"
  done
  note 'PASS: 9/9 verificacoes e 9/9 rejeicoes de adulteracao entre replicas'
  ;;
lab-business)
  lab_select "${2:?nome do lab}"; lab_verify
  for scenario in mfa cards admin; do
    lab_scenario "$scenario"
  done
  ledger ;;
lab-metrics)
  lab_select "${2:?nome do lab}"; lab_verify; cached prom/prometheus:v3.13.5
  lab --profile metrics up -d --no-deps --no-build --pull never prometheus-lab ;;
lab-load)
  lab_select "${2:?nome do lab}"; lab_verify
  cached "$P-load-generator:local"
  trap 'lab --profile load stop load-generator >/dev/null 2>&1 || true' EXIT
  lab --profile load up -d --no-deps --no-build --pull never load-generator
  sleep 30
  lab --profile load stop load-generator
  trap - EXIT
  ledger ;;
lab-stop)
  lab_select "${2:?nome do lab}"
  lab --profile load --profile metrics stop ;;
static) cached "$PY"; static_tests ;;
backend-build)
  p="cjbank-suite-$(date +%Y%m%d%H%M%S)-$RANDOM"
  suite(){ dc -p "$p" -f "$ROOT/infra/docker-compose.test.yml" "$@"; }
  [[ -z $(docker ps -aq --filter "label=com.docker.compose.project=$p") ]] || die 'suite ja existe'
  trap 'suite down >/dev/null 2>&1 || true' EXIT
  suite up --build --abort-on-container-exit --exit-code-from backend-tests
  ;;
volumes-backup-plan) monitor_preflight ;;
private-backup-plan) private_preflight ;;
private-backup) private_backup "${2:-}" ;;
private-check) private_check "${2:?pasta PRIVATE_BACKUP}" ;;
private-restore-check) private_check "${2:?pasta PRIVATE_BACKUP}" restore-test ;;
private-tls-check) private_check "${2:?pasta PRIVATE_BACKUP}" tls-test ;;
portability-rehearse) shift; portability_rehearse "$@" ;;
mobile-bundles) mobile_artifacts bundles "${2:-cjbank-mobile-consolidation:local}" ;;
mobile-native-plan) mobile_artifacts native-plan "${2:-cjbank-mobile-consolidation:local}" ;;
docs-inventory-plan) cached "$PY"; docs_inventory_plan ;;
consolidation-ci) consolidation_ci ;;
release-plan) release_plan ;;

volumes-boot-check) monitor_restore_check "${2:?pasta MONITOR_BACKUP}" boot "${3:-}" ;;
restore-roles-check) recovery_check "${2:?pasta BACKUP}" roles ;;
recovery-export) recovery_export "${2:-}" "${3:-}" "${4:-}" "${5:-}" "${6:-}" ;;
recovery-export-local) recovery_export_local "${2:-}" "${3:-}" "${4:-}" "${5:-}" ;;
recovery-rehearse) recovery_rehearse "${2:-}" "${3:-}" "${4:-}" "${5:-}" ;;
recovery-capsule-check) recovery_capsule_check "${2:?arquivo recovery.cjcap}" ;;
recovery-capsule-unpack) recovery_capsule_unpack "${2:-}" "${3:-}" "${4:-}" ;;
volumes-restore-check) monitor_restore_check "${2:?pasta MONITOR_BACKUP}" ;;
volumes-backup) monitor_backup "${2:-}" ;;
persistence-migrate) persistence_migrate "${2:-}" ;;
persistence-plan)
  cached "$PY"
  project=$(obs_project)
  main_dc -f "$ROOT/infra/docker-compose.persistence.yml" config --format json | py -c '
import json,sys
c=json.load(sys.stdin)
for service,key,dest in (("zabbix-server","zabbix_snmptraps","/var/lib/zabbix/snmptraps"),("zabbix-server","zabbix_export","/var/lib/zabbix/export"),("alertmanager","alertmanager_data","/alertmanager")):
    assert key in c["volumes"]
    matches=[v for v in c["services"][service]["volumes"] if v["target"]==dest]
    assert len(matches)==1 and matches[0]["type"]=="volume" and matches[0]["source"]==key
assert any(v.split(":")[0]=="/var/lib/postgresql/data" for v in c["services"]["postgres-monitor-init"]["tmpfs"])
print("PASS: overlay candidato, tres volumes nomeados e PGDATA temporario")'
  for service in zabbix-server alertmanager postgres-monitor-init; do
    id=$(main_dc ps --all -q "$service")
    [[ "$id" =~ ^[0-9a-f]{12,64}$ ]] || die "container unico esperado: $service"
    [[ $(docker inspect "$id" --format '{{index .Config.Labels "com.docker.compose.project"}}') == "$project" ]] || die 'projeto divergente'
    docker inspect "$id" | py -c '
import json,sys
c=json.load(sys.stdin)[0]
targets={"zabbix-server":{"/var/lib/zabbix/snmptraps","/var/lib/zabbix/export"},"alertmanager":{"/alertmanager"},"postgres-monitor-init":{"/var/lib/postgresql/data"}}[sys.argv[1]]
matches=[m for m in c["Mounts"] if m["Destination"] in targets]
assert len(matches)==len(targets) and {m["Destination"] for m in matches}==targets
assert all(m["Type"]=="volume" for m in matches)
for m in matches: print(sys.argv[1],m["Destination"],m["Name"],c["State"]["Status"])' "$service"
  done
  id=$(main_dc ps --all -q postgres-monitor-init)
  [[ $(docker inspect "$id" --format '{{.State.Status}} {{.State.ExitCode}}') == 'exited 0' ]] || die 'inicializador nao concluiu'
  volume=$(docker inspect "$id" --format '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}')
  [[ "$volume" =~ ^[0-9a-f]{64}$ ]] || die 'volume anonimo esperado'
  [[ $(docker volume inspect "$volume" --format '{{.Driver}}') == local ]] || die 'driver local esperado'
  [[ -z $(docker ps -q --filter "volume=$volume") ]] || die 'volume ainda utilizado por container ativo'
  docker run --rm --pull never --network none --read-only --cap-drop ALL --cap-add DAC_OVERRIDE --security-opt no-new-privileges --user 0:0 --memory 64m --pids-limit 16 --mount "type=volume,source=$volume,target=/check,readonly,volume-nocopy" --entrypoint python "$PY" -c '
import os
with os.scandir("/check") as entries:
    count=sum(1 for _ in entries)
print("PGDATA init top-level entries:",count)
if count:
    print("REVIEW: preservar volume nao vazio; nao descartar")
    raise SystemExit(2)
print("PASS: PGDATA anonimo vazio")'
  note 'PASS: plano declarativo e preflight; nenhum volume migrado ou servico recriado'
  ;;
recovery-plan)
  cached "$PY"
  project=$(obs_project)
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  mapfile -t ids < <(docker ps -aq --filter "label=com.docker.compose.project=$project")
  (( ${#ids[@]} > 0 )) || die 'nenhum container encontrado'
  {
    main_dc --profile mobile --profile autoscaling config --format json &&
    docker inspect "${ids[@]}" &&
    {
      docker volume ls --filter "label=com.docker.compose.project=$project" --format '{{.Name}}' &&
      printf '%s\n' '---ALL---' &&
      docker volume ls --format '{{.Name}}'
    } | py -c 'import json,sys
s=sys.stdin.read().splitlines()
assert s.count("---ALL---")==1
i=s.index("---ALL---")
print(json.dumps({"labelled":s[:i],"existing":s[i+1:]}))'
  } | docker run --rm -i --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --memory 128m --pids-limit 32 --mount "type=bind,source=$ROOT/scripts/consolidation/recovery-inventory.py,target=/inventory.py,readonly" --entrypoint python "$PY" /inventory.py
  ;;
backup) recovery_backup ;;
restore-check) recovery_check "${2:?pasta BACKUP}" ;;

obs-shadow-start)
  if obs_live_mode; then die 'coletor live ja configurado; use obs-live-check'; fi
  cached "$PY"
  project=$(obs_project)
  obs_dc config --format json | py -c '
import json,sys
c=json.load(sys.stdin); s=c["services"]["identity-shadow"]
assert s["command"][-1]==c["name"],"COMPOSE_PROJECT_NAME precisa coincidir"
assert s["read_only"] and str(s["user"])=="65534:65534"
assert not s.get("privileged") and not s.get("ports") and "ALL" in s["cap_drop"]
assert all(v["read_only"] and v["target"] in ("/collector/identity-shadow.py","/collector/observability-probe.py") for v in s["volumes"])
print("PASS: configuracao restrita do coletor paralelo")'
  obs_dc up -d --no-deps --no-build --pull never identity-shadow
  note 'Coletor paralelo iniciado; manter systemd atual ate prova de paridade'
  ;;
obs-shadow-check)
  project=$(obs_project)
  id=$(obs_dc ps -q identity-shadow)
  [[ -n "$id" ]] || die 'coletor paralelo nao iniciado'
  prev=0
  good=0
  for i in {1..36}; do
    if result=$(obs_shadow_check "$project" "$id" 2>&1); then
      seq=$(printf '%s\n' "$result" | awk '/^shadow sequence:/ {print $3}')
      if [[ "$seq" =~ ^[0-9]+$ ]] && (( seq > prev )); then
        printf '%s\n' "$result"
        prev=$seq
        good=$((good+1))
        if (( good>=2 )); then note 'PASS: dois snapshots distintos com paridade exata; systemd ainda ativo'; exit 0; fi
      fi
    else
      good=0
    fi
    sleep 5
  done
  printf '%s\n' "$result"
  docker logs --tail 12 "$id" >&2
  die 'paridade recorrente nao confirmada; manter coletor atual'
  ;;
obs-shadow-stop)
  if obs_live_mode; then die 'coletor live configurado; use obs-live-rollback'; fi
  obs_dc stop identity-shadow
  ;;
obs-live-preflight)
  obs_live_preflight
  note 'PASS: preflight; coletor atual e timer nao alterados'
  ;;
obs-live-migrate)
  [[ "${2:-}" == --confirm ]] || die 'use --confirm para substituir o timer do usuario'
  if obs_live_mode; then die 'coletor live ja configurado; use obs-live-check'; fi
  [[ $(systemctl --user is-enabled "$IDENTITY_TIMER") == enabled ]] || die 'timer legado nao esta habilitado'
  systemctl --user is-active --quiet "$IDENTITY_TIMER" || die 'timer legado nao esta ativo'
  project=$(obs_project)
  id=$(obs_dc ps -q identity-shadow)
  [[ -n "$id" ]] || die 'coletor shadow ausente'
  obs_shadow_check "$project" "$id"
  obs_live_preflight
  # From here a failure attempts a rollback. No volume or principal service is recreated.
  trap 'rc=$?; trap - EXIT; if (( rc != 0 )); then note "ROLLBACK: restaurando timer anterior"; obs_restore_timer || note "CRITICAL: rollback nao confirmado; verificar estado manualmente"; fi; exit "$rc"' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  systemctl --user disable --now "$IDENTITY_TIMER"
  systemctl --user stop "$IDENTITY_SERVICE"
  if systemctl --user is-active --quiet "$IDENTITY_TIMER" || systemctl --user is-active --quiet "$IDENTITY_SERVICE"; then die 'writer anterior ainda ativo'; fi
  obs_live_dc up -d --no-deps --no-build --pull never --force-recreate identity-shadow
  id=$(obs_live_dc ps -q identity-shadow)
  [[ -n "$id" ]] || die 'coletor live nao iniciado'
  obs_live_wait "$project" "$id" || die 'paridade da publicacao nao confirmada'
  trap - EXIT INT TERM
  note 'PASS: migracao do coletor; timer legado desabilitado, metricas reais preservadas'
  ;;
obs-live-check)
  obs_live_mode || die 'coletor live nao configurado'
  if systemctl --user is-active --quiet "$IDENTITY_TIMER" || systemctl --user is-active --quiet "$IDENTITY_SERVICE"; then die 'writer legado ainda ativo'; fi
  project=$(obs_project); id=$(obs_live_dc ps -q identity-shadow)
  [[ -n "$id" ]] || die 'coletor live parado'
  obs_live_wait "$project" "$id" || die 'paridade live nao confirmada'
  ;;
obs-live-rollback)
  [[ "${2:-}" == --confirm ]] || die 'use --confirm para restaurar o coletor antigo'
  obs_live_mode || die 'coletor live nao configurado'
  obs_restore_timer
  ;;
obs-freshness-plan) obs_freshness_plan ;;
obs-freshness-activate) obs_freshness_activate "${2:-}" ;;
obs-alert-delivery) obs_alert_delivery "${2:-}" "${3:-}" ;;
obs-login-metrics-check) obs_login_metrics_check ;;
obs-pqc-log-check) obs_pqc_log_check "${2:-}" ;;
obs-auth-metrics-deploy) auth_metrics_deploy "${2:-}" ;;
obs-alert-pipeline) final_alert_pipeline "${2:-}" ;;
autoscale-feed-timer-start) feed_timer_start "${2:-}" ;;
autoscale-feed-timer-status) feed_timer_status ;;
autoscale-feed-timer-stop) feed_timer_stop "${2:-}" ;;
recovery-capsule-hash) final_capsule_manifest "${2:?capsula}" ;;
recovery-capsule-copy) final_capsule_copy "${2:-}" "${3:-}" "${4:-}" ;;
recovery-reimport-compare) final_reimport_compare "${2:-}" "${3:-}" ;;
recovery-core-check) recovered_core_check "${2:-}" "${3:-}" ;;
r06-r07-finalize) finalize_r06_r07 "${2:-}" "${3:-}" "${4:-}" "${5:-}" "${6:-}" ;;
autoscale-worker-start) worker_start "${2:-}" ;;
autoscale-feed) worker_feed "${2:-}" ;;
autoscale-feed-watch) worker_watch "${2:-}" ;;
autoscale-worker-status) worker_status ;;
autoscale-worker-stop) worker_stop "${2:-}" ;;
autoscale-advisor|autoscale-publish|autoscale-capture)
  mode=evaluate
  if [[ "$cmd" == autoscale-capture ]]; then mode=capture; fi
  if [[ "$cmd" == autoscale-publish ]]; then
    if worker_active; then die "worker ativo; use autoscale-feed"; fi
    [[ "${2:-}" == --confirm ]] || die 'use --confirm para publicar apenas dry-run'
    [[ $(id -u) != 0 ]] || die 'execute como usuario normal'
    command -v flock >/dev/null || die 'flock necessario para coordenar writer legado'
    # Same default per-user lock used by the host-side controller.
    lock="${TMPDIR:-/tmp}/cjbank-scale-$(id -u).lock"
    [[ ! -L "$lock" && ( ! -e "$lock" || ( -f "$lock" && -O "$lock" ) ) ]] || die 'lock invalido'
    exec 9>>"$lock"
    flock -n 9 || die 'outro controlador do usuario em execucao'
    if worker_active; then die 'worker ativo; use autoscale-feed'; fi
    obs_live_preflight
    mode=publish
  fi
  project=$(obs_project)
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  network="${project}_observability_net"
  [[ $(docker network inspect "$network" --format '{{index .Labels "com.docker.compose.project"}}') == "$project" ]] || die 'rede divergente'
  started=$(date +%s)
  config=$(main_dc config --format json | advisor_run none config)
  inventory=$(main_dc ps --all --format json | advisor_run none inventory)
  for pool_service in auth-service accounts-api; do
    mapfile -t pool_ids < <(main_dc ps --all -q "$pool_service")
    (( ${#pool_ids[@]} > 0 )) || die "replicas de $pool_service ausentes"
    docker inspect "${pool_ids[@]}" | py -c '
import json,sys
cfg=json.loads(sys.argv[1]); service=sys.argv[2]
for row in json.load(sys.stdin):
    env=dict(x.split("=",1) for x in row["Config"]["Env"] if "=" in x)
    assert row["Config"]["Labels"]["com.docker.compose.project"]==cfg["project"]
    assert row["Config"]["Labels"]["com.docker.compose.service"]==service
    assert int(env["DB_POOL_MAX_SIZE"])==cfg["pools"][service]
' "$config" "$pool_service" || die "pool real diverge do Compose: $pool_service"
  done
  edge=$(main_dc ps -q tls-edge)
  [[ "$edge" =~ ^[0-9a-f]{12,64}$ ]] || die 'TLS edge unico nao encontrado'
  edge_source=$(docker inspect "$edge" --format '{{range .Mounts}}{{if eq .Destination "/etc/nginx/nginx.conf"}}{{.Source}}{{end}}{{end}}')
  [[ "${edge_source##*/}" == nginx.pqc.conf ]] || die 'TLS edge nao esta em modo PQC'
  [[ -z $(docker ps -q --filter "label=com.docker.compose.project=$project" --filter 'label=com.docker.compose.service=autoscaler') ]] || die 'autoscaler legado em execucao'
  db_capacity=$(main_dc exec -T db sh -ec 'export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"; exec mariadb --protocol=socket -uroot -N -e "SELECT @@max_connections"')
  [[ "$db_capacity" =~ ^[0-9]+$ ]] || die 'limite real de conexoes invalido'
  printf '%s\n%s\n%s\n%s\n' "$config" "$inventory" "$started" "$db_capacity" | py -c '
import json,sys
cfg=json.loads(sys.stdin.readline())
data=json.loads(sys.stdin.readline())
data.update(config=cfg,captured_at=int(sys.stdin.readline()),db_capacity=int(sys.stdin.readline()),pqc_edge=True)
assert cfg["project"]==sys.argv[1]
print(json.dumps(data))' "$project" | {
    if [[ "$mode" == capture ]]; then cat; else advisor_run "$network" "$mode"; fi
  }
  ;;
autoscale-watch)
  [[ "${2:-}" == --confirm ]] || die 'use --confirm para renovar metricas dry-run em foreground'
  note 'Watch dry-run: Ctrl+C encerra; nunca aplica escala'
  while true; do
    if ! bash "$ROOT/scripts/cjbank.sh" autoscale-publish --confirm; then
      note 'REVIEW: ciclo nao confirmado; verificar logs, nao renovar snapshot artificialmente'
    fi
    sleep 90
  done
  ;;
loki-probe)
  cached "$PY"
  project=$(obs_project)
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  network="$project"_observability_net
  [[ $(docker network inspect "$network" --format '{{index .Labels "com.docker.compose.project"}}') == "$project" ]] || die 'rede de observabilidade divergente'
  docker run --rm --pull never --network "$network" --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --memory 128m --pids-limit 32 -e PYTHONDONTWRITEBYTECODE=1 --mount "type=bind,source=$ROOT/scripts/consolidation/loki-probe.py,target=/probe.py,readonly" --entrypoint python "$PY" /probe.py "$project"
  ;;
obs-panel-queries)
  cached "$PY"
  project=$(obs_project)
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  network="$project"_observability_net
  [[ $(docker network inspect "$network" --format '{{index .Labels "com.docker.compose.project"}}') == "$project" ]] || die 'rede divergente'
  docker run --rm --pull never --network "$network" --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --memory 192m --pids-limit 32 --mount "type=bind,source=$ROOT/scripts/consolidation/panel-query-audit.py,target=/audit.py,readonly" --mount "type=bind,source=$ROOT/monitoring/grafana/provisioning/dashboards/json,target=/dashboards,readonly" --entrypoint python "$PY" /audit.py
  ;;
obs-functional)
  cached "$PY"
  project=$(obs_project)
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  network="$project"_observability_net
  [[ $(docker network inspect "$network" --format '{{index .Labels "com.docker.compose.project"}}') == "$project" ]] || die 'rede divergente'
  [[ -d "$ROOT/monitoring/grafana/provisioning/dashboards/json" ]] || die 'dashboards ausentes'
  # Compose secrets are filtered in a no-network container; only the three
  # needed fields reach the temporary API reader on stdin, never arguments.
  main_dc config --format json | py -c '
import json,sys
env=json.load(sys.stdin)["services"]["grafana"]["environment"]
keys={"grafana_user":"GF_SECURITY_ADMIN_USER","grafana_password":"GF_SECURITY_ADMIN_PASSWORD","zabbix_password":"ZABBIX_GRAFANA_PASSWORD"}
out={k:env[v] for k,v in keys.items()}
assert all(isinstance(v,str) and v for v in out.values())
print(json.dumps(out))' |
    docker run --rm -i --pull never --network "$network" --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --memory 128m --pids-limit 32 --mount "type=bind,source=$ROOT/scripts/consolidation/monitoring-functional.py,target=/audit.py,readonly" --mount "type=bind,source=$ROOT/monitoring/grafana/provisioning/dashboards/json,target=/dashboards,readonly" --entrypoint python "$PY" /audit.py
  ;;
obs-audit)
  cached "$PY"
  project=$(obs_project)
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  network="$project"_observability_net
  [[ $(docker network inspect "$network" --format '{{index .Labels "com.docker.compose.project"}}') == "$project" ]] || die 'rede de observabilidade divergente'
  docker ps --filter "label=com.docker.compose.project=$project" --no-trunc --format '{{.ID}} {{.Names}}' |
    docker run --rm -i --pull never --network "$network" --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --memory 128m --pids-limit 32 -e PYTHONDONTWRITEBYTECODE=1 --mount "type=bind,source=$ROOT/scripts/consolidation/observability-probe.py,target=/audit/observability-probe.py,readonly" --mount "type=bind,source=$ROOT/scripts/consolidation/observability-audit.py,target=/audit/audit.py,readonly" --entrypoint python "$PY" /audit/audit.py "$project"
  ;;
obs-probe)
  cached "$PY"
  project=$(main_dc config --format json | py -c 'import json,sys;print(json.load(sys.stdin)["name"])')
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'nome de projeto invalido'
  network="$project"_observability_net
  [[ $(docker network inspect "$network" --format '{{index .Labels "com.docker.compose.project"}}') == "$project" ]] || die 'rede de observabilidade divergente'
  docker ps --filter "label=com.docker.compose.project=$project" --no-trunc --format '{{.ID}} {{.Names}}' |
    docker run --rm -i --pull never --network "$network" --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --memory 128m --pids-limit 32 --mount "type=bind,source=$ROOT/scripts/consolidation/observability-probe.py,target=/probe.py,readonly" --entrypoint python "$PY" /probe.py
  ;;
runtime-plan) runtime_plan ;;
mobile-local)
  mode="${2:-}"; [[ "$mode" == web || "$mode" == native ]] || die 'modo web ou native'
  [[ "${3:-}" == --confirm ]] || die 'use --confirm para recriar apenas mobile'
  runtime_plan
  project=$(runtime_dc config --format json | py -c 'import json,sys;print(json.load(sys.stdin)["name"])')
  for service in cloudflared cloudflared-metro; do
    [[ -z $(docker ps -q --filter "label=com.docker.compose.project=$project" --filter "label=com.docker.compose.service=$service") ]] || die 'tunnel ativo; nao alterar mobile'
  done
  img=cjbank-mobile-consolidation:local
  cached "$img"
  # Refuse stale package manifests and app source; no host npm.
  docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --mount "type=bind,source=$ROOT/apps/mobile,target=/source,readonly" --entrypoint sh "$img" -ec 'for f in package.json package-lock.json app.json App.js nfc-api.js nfc-api.web.js; do cmp "/source/$f" "/app/$f" || exit 1; done' || die 'imagem Mobile divergente; execute mobile-build explicitamente'
  mobile_check "$img"
  old=$(runtime_dc ps -q mobile)
  if [[ -n "$old" ]]; then
    old_image=$(docker inspect --format '{{.Image}}' "$old")
    docker image tag "$old_image" "cjbank-mobile-rollback:$(date +%Y%m%d%H%M%S)"
  fi
  # Project image expected by Compose, keep other images and volumes untouched.
  docker image tag "$img" "$project-mobile:latest"
  if [[ "$mode" == web ]]; then
    runtime_dc -f "$ROOT/infra/docker-compose.mobile-web.yml" up -d --no-deps --no-build --pull never mobile
  else
    runtime_dc up -d --no-deps --no-build --pull never mobile
  fi
  id=$(runtime_dc ps -q mobile)
  [[ -n "$id" ]] || die 'mobile nao iniciado'
  for i in {1..60}; do
    if docker exec "$id" node -e 'fetch("http://127.0.0.1:8081/status",{signal:AbortSignal.timeout(2000)}).then(async r=>{if(!r.ok||!(await r.text()).includes("packager-status:running"))process.exit(1)}).catch(()=>process.exit(1))' >/dev/null 2>&1; then
      note "PASS: Metro local ($mode); interface, CORS, APIs e NFC ainda requerem teste"
      exit 0
    fi
    sleep 2
  done
  die 'Metro nao confirmou readiness; verificar logs locais'
  ;;
mobile-check) mobile_check "${2:-cj-project-mobile:latest}" ;;
mobile-build)
  docker build --pull=false -t cjbank-mobile-consolidation:local "$ROOT/apps/mobile"
  mobile_check cjbank-mobile-consolidation:local ;;
mobile-android)
  img="${2:?imagem Android local com SDK/JDK e dependencias Expo}"
  cached "$img"
  d=$(mktemp -d "$STATE/android-build-XXXXXXXX")
  docker run --rm --pull never --network none --security-opt no-new-privileges --mount "type=bind,source=$ROOT/apps/mobile,target=/source,readonly" --mount "type=bind,source=$d,target=/output" --user "$(id -u):$(id -g)" --entrypoint sh "$img" -ec 'command -v java; test -n "$ANDROID_HOME"; test -d /app/node_modules; cd /source; tar --exclude=./node_modules --exclude=./.expo --exclude=./android --exclude=./ios --exclude=./dist -cf - . | tar -xf - -C /output; cp -a /app/node_modules /output/; cd /output; export HOME=/output/.home EXPO_NO_TELEMETRY=1; mkdir -p "$HOME"; ./node_modules/.bin/expo prebuild --platform android --no-install; cd android; ./gradlew --offline --no-daemon --max-workers=2 assembleDebug; test -s app/build/outputs/apk/debug/app-debug.apk'
  note "PASS: APK debug em $d/android/app/build/outputs/apk/debug/app-debug.apk"
  ;;
init-env)
  git check-ignore -q infra/.env || die 'infra/.env deve ser ignorado'
  [[ ! -e infra/.env && ! -L infra/.env ]] || die 'infra/.env existente; nao sobrescrever'
  f=$(mktemp "$STATE/env-XXXXXXXX"); new_env cj-project > "$f"
  (set -o noclobber; cat "$f" > infra/.env)
  rm -f "$f"; chmod 600 infra/.env; note 'PASS: .env gerado; integracoes externas permanecem opcionais' ;;
cert-init)
  img="${2:?imagem local com bash e openssl}"
  cached "$img"; git check-ignore -q infra/.local-ca/ca.key || die 'CA deve ser ignorada'
  [[ ! -L infra/.local-ca && ! -e infra/.local-ca/server.key && ! -e infra/.local-ca/server.crt ]] || die 'certificado existente; nao sobrescrever'
  docker run --rm --pull never --network none --user "$(id -u):$(id -g)" --mount "type=bind,source=$ROOT,target=/src" -w /src --entrypoint bash "$img" scripts/dev-ca.sh
  ;;
install-build)
  [[ -s infra/.local-ca/server.crt && -s infra/.local-ca/server.key && -s infra/.local-ca/ca.crt ]] || die 'CA/certificados ausentes'
  project=$(main_dc config --format json | py -c 'import sys,json;print(json.load(sys.stdin)["name"])')
  [[ -z $(docker ps -aq --filter "label=com.docker.compose.project=$project") ]] || die 'install-build exige projeto novo; nao altera instalacao existente'
  [[ -z $(docker volume ls -q --filter "label=com.docker.compose.project=$project") ]] || die 'volumes existentes; use restauracao planejada'
  mkdir -p infra/.autoscaler-metrics
  mapfile -t services < <(main_dc config --services | grep -vxE 'load-generator|mobile|autoscaler')
  (( ${#services[@]} > 0 )) || die 'config vazia'
  main_dc up -d --build --wait --wait-timeout 240 "${services[@]}"
  note 'Stack nova iniciada; validar CA, observabilidade, Mobile e testes antes de homologar'
  ;;
status) main_dc ps -a ;;
start)
  [[ "${2:-}" == --confirm ]] || die "use start --confirm somente apos consolidar overlays; pode recriar containers"
  note 'Iniciando stack declarada HTTPS/PQC; usa overlay permanente e nao habilita perfis WAN/Mobile'
  [[ -s infra/.local-ca/server.crt && -s infra/.local-ca/server.key && -s infra/.local-ca/ca.crt ]] || die 'CA/certificados ausentes'
  mkdir -p infra/.autoscaler-metrics
  main_dc config --quiet; main_dc up -d --no-build --pull never --wait --wait-timeout 180 ;;
stop) [[ "${2:-}" == --confirm ]] || die "use stop --confirm para parar a stack principal"; main_dc stop ;;
audit)
  if [[ -f scripts/audit-cjbank-portability.sh ]]; then bash scripts/audit-cjbank-portability.sh
  elif [[ -f audit-cjbank-portability.sh ]]; then bash audit-cjbank-portability.sh
  else die 'auditor ainda precisa ser incorporado do checkpoint local'; fi ;;
report)
  cat "$ROOT/docs/referencia/status-consolidacao.md"
  note 'LIMIT: resumo versionado; executar testes atuais para homologar o HEAD.'
  ;;
*) usage; exit 2 ;;
esac
