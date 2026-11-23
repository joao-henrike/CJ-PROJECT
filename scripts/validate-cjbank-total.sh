#!/usr/bin/env bash
# CJ Bank: auditoria full-stack HTTPS local, sem alterar dados/containers existentes.
# Uso: bash scripts/validate-cjbank-total.sh
# Suite isolada adicional: CJ_DEEP=1 bash scripts/validate-cjbank-total.sh
set -o pipefail
umask 077
cd "$(dirname "$0")/.." || exit 2
# Detect the effective Compose project instead of assuming a fixed container prefix.
# Explicit CJ_PROJECT is retained for supervised advanced use only.
PROJECT="${CJ_PROJECT:-}"
DEEP="${CJ_DEEP:-0}"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="/tmp/cjbank-validacao-$STAMP-$$"
mkdir -p "$OUT" || exit 2
REPORT="$OUT/relatorio.log"
TSV="$OUT/resultados.tsv"
printf 'status\tteste\n' >"$TSV"
exec > >(tee "$REPORT") 2>&1

PASS=0; FAIL=0; WARN=0; SKIP=0
mark() {
  case "$1" in PASS) PASS=$((PASS+1));; FAIL) FAIL=$((FAIL+1));; WARN) WARN=$((WARN+1));; SKIP) SKIP=$((SKIP+1));; esac
  printf '%s\t%s\n' "$1" "$2" >>"$TSV"
  printf '[%s] %s\n' "$1" "$2"
}
run() {
  local name="$1" result rc
  shift
  if result="$("$@" 2>&1)"; then
    mark PASS "$name"
  else
    rc=$?
    mark FAIL "$name (exit $rc)"
    printf '%s\n' "$result" | tail -n 12
  fi
}
section() { printf '\n========== %s ==========\n' "$*"; }
docker_cmd() { if (( DOCKER_SUDO )); then sudo docker "$@"; else command docker "$@"; fi; }
compose() {
  docker_cmd compose -p "$PROJECT" --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
http() {
  local status
  status="$(curl --noproxy '*' -sS --max-time 12 -o /dev/null \
    -w '%{http_code}' "https://cjbank.com$1")" || return 1
  if [[ "$status" != "$2" ]]; then
    echo "$1: HTTP $status; esperado $2"
    return 1
  fi
}
local_status() {
  local status
  status="$(curl --noproxy '*' -sS --max-time 12 -o /dev/null \
    -w '%{http_code}' "http://127.0.0.1:$1$2")" || return 1
  if [[ "$status" != 200 ]]; then echo "HTTP $status"; return 1; fi
}

printf 'CJ BANK — VALIDADOR TOTAL HTTPS LOCAL\n'
printf 'Data: %s | Projeto Docker: %s\n' "$(date -Is)" "${PROJECT:-deteccao automatica}"
printf 'Relatorio privado: %s\n' "$REPORT"
printf 'Modo: leitura; DEEP=%s (somente a suite isolada usa containers temporarios)\n' "$DEEP"
printf 'NAO executa down -v, prune, migracoes, cadastros ou pagamentos reais.\n'
if [[ ! -f infra/.env || ! -f infra/docker-compose.yml ]]; then
  mark FAIL "Projeto ou infra/.env ausente"
  exit 2
fi
DOCKER_SUDO=0
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  mark PASS "Acesso Docker sem sudo"
elif command -v docker >/dev/null 2>&1 && command -v sudo >/dev/null 2>&1 &&
     sudo -v && sudo docker info >/dev/null 2>&1; then
  DOCKER_SUDO=1
  mark PASS "Acesso Docker via sudo"
else
  mark FAIL "Docker Engine indisponivel"
  exit 2
fi

if [[ -z "$PROJECT" ]]; then
  # The JSON contains interpolated secrets: stream it only into Python;
  # never print docker compose config or copy it to the report.
  PROJECT="$(docker_cmd compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml config --format json \
    | python3 -c 'import json,sys; n=json.load(sys.stdin).get("name"); assert isinstance(n,str) and n.strip(); print(n)')" || {
    mark FAIL "Nao foi possivel identificar o projeto Docker Compose"
    exit 2
  }
fi
printf 'Projeto Docker efetivo: %s\n' "$PROJECT"

section "01/12 - Repositorio, integridade e segredos"
run "Git: whitespace e diff" git diff --check
run "Git: staging" git diff --cached --check
if [[ -n "$(git status --porcelain 2>/dev/null)" ]]; then
  mark WARN "Working tree com alteracoes locais (nenhuma foi descartada)"
else
  mark PASS "Working tree limpo"
fi
if git ls-files --error-unmatch infra/.env >/dev/null 2>&1; then
  mark FAIL ".env versionado"
elif git check-ignore -q infra/.env; then
  mark PASS ".env nao versionado e ignorado"
else
  mark WARN ".env nao aparece no gitignore"
fi
for secret in infra/.local-ca/ca.key infra/.local-ca/server.key; do
  if git ls-files --error-unmatch "$secret" >/dev/null 2>&1; then
    mark FAIL "Chave privada rastreada: $secret"
  else
    mark PASS "Chave privada fora do Git: $secret"
  fi
done
run "Variaveis obrigatorias, duplicatas, permissoes (sem imprimir valores)" python3 -c '
from pathlib import Path
import stat,sys
p=Path("infra/.env"); vars={};dup=set()
for raw in p.read_text().splitlines():
    s=raw.strip()
    if not s or s.startswith("#") or "=" not in s: continue
    k,v=s.split("=",1);k=k.strip()
    if k in vars:dup.add(k)
    vars[k]=v.strip()
required=["MARIADB_ROOT_PASSWORD","MARIADB_DATABASE","DB_APP_PASSWORD","JWT_SECRET","GRAFANA_ADMIN_PASSWORD","ZABBIX_DB_PASSWORD"]
issues=[k+" ausente" for k in required if not vars.get(k)]
if len(vars.get("JWT_SECRET",""))<32: issues.append("JWT_SECRET muito curto")
if dup: issues.append("variaveis duplicadas: "+",".join(sorted(dup)))
if stat.S_IMODE(p.stat().st_mode)&0o077: issues.append("permissoes do .env (esperado 600)")
for issue in issues:print(issue)
sys.exit(bool(issues))
'
for file in README.md infra/docker-compose.yml infra/docker-compose.https.yml \
 infra/docker-compose.security.yml apps/frontend/public/index.html \
 apps/tls-edge/nginx.conf apps/firewall/nginx.conf apps/gateway/nginx.conf \
 db/mariadb/001_schema.sql monitoring/zabbix/bootstrap.py \
 monitoring/prometheus/prometheus.yml scripts/test-cjbank-local.sh; do
  if [[ -f "$file" ]]; then mark PASS "Arquivo: $file"; else mark FAIL "Arquivo ausente: $file"; fi
done

section "02/12 - Codigo, front, testes, sintaxe e acessibilidade"
run "Landing: hierarquia, recursos, IDs e links locais" python3 -c '
from html.parser import HTMLParser
from pathlib import Path
import sys
class Parser(HTMLParser):
 def __init__(self):super().__init__();self.ids=[];self.links=[]
 def handle_starttag(self,tag,attrs):
  d=dict(attrs)
  if "id" in d:self.ids.append(d["id"])
  if "href" in d:self.links.append(d["href"])
s=Path("apps/frontend/public/index.html").read_text()
p=Parser();p.feed(s)
bad=[v for v in p.ids if p.ids.count(v)>1]
bad += [x for x in p.links if x.startswith("#") and x[1:] not in p.ids]
bad += [m for m in ("CJ BANK","preview-card","poster-shell","motion.css","motion.js","/app.html","/cadastro.html") if m not in s]
print("IDs:",len(p.ids),"Links:",len(p.links),"Problemas:",len(bad))
for x in set(bad):print("ERRO:",x)
sys.exit(bool(bad))
'
run "Sintaxe scripts Shell (Bash -n)" bash -c '
set -e
while IFS= read -r -d "" path; do
  bash -n "$path"
done < <(find scripts db monitoring -type f -name "*.sh" \
  -not -path "*/node_modules/*" -not -path "*/.venv/*" -print0)
'
run "Sintaxe Python sem gerar .pyc" python3 -c '
import pathlib,subprocess,sys
paths=subprocess.check_output(["git","ls-files","*.py"],text=True).splitlines()
errors=[]
for path in paths:
 try:compile(pathlib.Path(path).read_text(),path,"exec")
 except Exception as exc:errors.append((path,exc))
for path,e in errors:print(path,e)
print("Arquivos Python:",len(paths))
sys.exit(bool(errors))
'
if command -v node >/dev/null 2>&1; then
  run "Testes JS: integracao das 8 telas com APIs" node scripts/test-frontend-integration.cjs
  run "Testes JS: motion/acessibilidade" node scripts/test-frontend-motion.cjs
  if [[ -f apps/mobile/test/banking-logic.test.cjs ]]; then
    run "Testes JS: logica bancaria mobile" node --test apps/mobile/test/banking-logic.test.cjs
  fi
else
  mark SKIP "Node.js ausente: testes frontend/mobile"
fi
if command -v ruff >/dev/null 2>&1; then
  run "Ruff backend F/ASYNC" ruff check apps/backend --select F,ASYNC --ignore ASYNC109
else
  mark SKIP "Ruff indisponivel"
fi

section "03/12 - Docker Compose e hardening do HTTPS"
run "Configuracao Compose: base+HTTPS+security" compose config --quiet
compose_port_policy() {
  # Redigir somente os campos publicos; nunca imprimir o JSON do Compose:
  # ele contem variaveis e segredos interpolados.
  compose config --format json | python3 -c '
import json,sys
d=json.load(sys.stdin)["services"]
fw=d["firewall"].get("ports") or []
tls=d["tls-edge"].get("ports") or []
ok=not fw and any(str(p.get("host_ip"))=="127.0.0.1" and str(p.get("published"))=="443" for p in tls)
print("firewall portas:",len(fw),"tls-edge:",[(p.get("host_ip"),p.get("published")) for p in tls])
sys.exit(not ok)
'
}
run "Portas declaradas: 443 loopback e firewall nao exposto" compose_port_policy
run "Nginx TLS-edge: sintaxe" compose exec -T tls-edge nginx -t
run "Nginx firewall: sintaxe" compose exec -T firewall nginx -t
run "Nginx gateway: sintaxe" compose exec -T gateway nginx -t

section "04/12 - Containers, replicas, saude e persistencia"
check_services() {
  local services svc ids id info state ec health count bad=0
  services="$(compose config --services)" || return 1
  while IFS= read -r svc; do
    [[ -n "$svc" ]] || continue
    ids="$(compose ps -a -q "$svc" 2>/dev/null)" || ids=""
    if [[ -z "$ids" ]]; then
      case "$svc" in mobile|autoscaler) echo "OPCIONAL parado: $svc";continue;; esac
      echo "ERRO: servico sem container: $svc";bad=$((bad+1));continue
    fi
    count=0
    while IFS= read -r id; do
      [[ -n "$id" ]] || continue
      count=$((count+1))
      info="$(docker_cmd inspect --format '{{.State.Status}}|{{.State.ExitCode}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$id")" || { bad=$((bad+1));continue; }
      IFS='|' read -r state ec health <<<"$info"
      if [[ "$svc" == "zabbix-bootstrap" && "$state" == exited && "$ec" == 0 ]]; then continue; fi
      if [[ "$state" != running || "$health" == unhealthy ]]; then
        echo "ERRO: $svc: $state/$health/exit=$ec";bad=$((bad+1))
      fi
    done <<<"$ids"
    echo "$svc: $count container(s)"
  done <<<"$services"
  ((bad==0))
}
run "Estado de TODOS os servicos Compose ativos" check_services
check_published_ports() {
  docker_cmd ps -a --filter "label=com.docker.compose.project=$PROJECT" --format '{{.ID}}' |
    while IFS= read -r id; do
      docker_cmd inspect --format '{{json .HostConfig.PortBindings}}' "$id"
    done | python3 -c '
import sys,json
bad=[];count=0
for line in sys.stdin:
 if not line.strip():continue
 count+=1
 for port,values in (json.loads(line) or {}).items():
  for val in values or []:
   if val.get("HostIp") not in ("127.0.0.1","::1"):bad.append(port+" em "+str(val.get("HostIp")))
print("Containers:",count,"portas inseguras:",bad)
sys.exit(not count or bool(bad))
'
}
run "Portas Docker publicadas somente no loopback" check_published_ports
check_volumes() {
  local svc path id
  for entry in "db:/var/lib/mysql" "zabbix-db:/var/lib/postgresql/data" \
               "grafana:/var/lib/grafana" "prometheus:/prometheus" "loki:/loki"; do
    svc="$(printf '%s' "$entry" | cut -d: -f1)"
    path="$(printf '%s' "$entry" | cut -d: -f2)"
    id="$(compose ps -q "$svc" | head -n 1)"
    [[ -n "$id" ]] || { echo "Sem container para $svc";return 1; }
    docker_cmd inspect --format '{{json .Mounts}}' "$id" |
      python3 -c 'import sys,json;a=json.load(sys.stdin);sys.exit(not any(m.get("Destination")==sys.argv[1] and m.get("Type")=="volume" for m in a))' "$path" || {
      echo "Volume ausente: $svc $path";return 1;
    }
  done
}
run "Volumes: banco, Zabbix, Grafana, Prometheus e Loki" check_volumes

section "05/12 - DNS, CA, certificado, SAN e HTTPS"
run "Suite oficial HTTPS cjbank.com completa" bash scripts/test-cjbank-local.sh
if openssl x509 -in infra/.local-ca/server.crt -noout -checkend 604800 >/dev/null 2>&1; then
  mark PASS "Certificado TLS valido por mais de 7 dias"
else
  mark WARN "Certificado TLS vencido ou expira em ate 7 dias"
fi

section "06/12 - Todas as paginas e recursos web essenciais"
for route in / /index.html /app.html /login.html /cadastro.html /dashboard.html \
 /conta.html /transferencias.html /pagamentos.html /pix.html /perfil.html /admin.html \
 /assets/js/login.js /assets/js/dashboard.js /assets/css/motion.css /assets/js/motion.js; do
  run "HTTP 200 $route" http "$route" 200
done

section "07/12 - APIs, autorizacao, borda e exposicao indevida"
for route in /api/auth/health /api/accounts/health /api/payments/health /firewall-health; do
  run "API 200 $route" http "$route" 200
done
run "Sem JWT: conta protegida retorna 401" http /api/accounts/balance/me 401
for route in /metrics /api/auth/metrics /api/accounts/metrics /api/payments/metrics \
 /openapi.json /.env /.git/config; do
  run "Rota sensivel privada $route" http "$route" 404
done
method_check() {
  local code
  code="$(curl --noproxy '*' -sS --max-time 10 -o /dev/null -w '%{http_code}' -X "$1" "https://cjbank.com$2")" || return 1
  [[ "$code" == "$3" ]] || { echo "HTTP $code esperado $3";return 1; }
}
run "Firewall rejeita TRACE (405)" method_check TRACE / 405
run "Sem JWT: POST transferencia retorna 401" method_check POST /api/accounts/transfers 401
check_headers() {
  local h
  h="$(curl --noproxy '*' -sSI --max-time 10 https://cjbank.com/)" || return 1
  for k in X-Content-Type-Options X-Frame-Options Referrer-Policy; do
    echo "$h" | grep -qi "^$k:" || return 1
  done
}
run "Cabecalhos basicos de seguranca" check_headers
duplicates="$(curl --noproxy '*' -sSI --max-time 8 https://cjbank.com/ | tr -d '\r' | awk -F: '/^(X-Content-Type-Options|X-Frame-Options|Referrer-Policy):/ {x[tolower($1)]++} END{for(k in x)if(x[k]>1)print k}' | paste -sd, -)"
if [[ -n "$duplicates" ]]; then
  mark WARN "Cabecalhos duplicados (TLS-edge + firewall): $duplicates"
else
  mark PASS "Cabecalhos basicos sem duplicacao"
fi
cors_check() {
  local headers
  headers="$(curl --noproxy '*' -sS --max-time 10 -D - -o /dev/null \
    -X OPTIONS -H 'Origin: https://externo-nao-autorizado.invalid' \
    -H 'Access-Control-Request-Method: POST' https://cjbank.com/api/auth/login)" || return 1
  ! printf '%s\n' "$headers" | grep -qi '^Access-Control-Allow-Origin: https://externo-nao-autorizado.invalid'
}
run "CORS nao libera origem arbitraria" cors_check

section "08/12 - Banco transacional e PostgreSQL Zabbix: consultas read-only"
run "MariaDB: SELECT 1 (socket)" compose exec -T db sh -ec \
 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot -N -e "SELECT 1;"'
run "MariaDB: schema contem tabelas" compose exec -T db sh -ec \
 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot "$MARIADB_DATABASE" -N -e "SHOW TABLES" | grep -q .'
run "PostgreSQL Zabbix: pg_isready" compose exec -T zabbix-db sh -ec \
 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'

section "09/12 - Observabilidade: 8 servicos HTTP"
# Loki /ready pode responder 503 durante inicializacao; a causa esta no corpo
# da resposta (ingester/ring/servicos). Retry curto evita falso negativo transitorio.
loki_ready() {
  local code body attempt
  for attempt in 1 2 3; do
    body="$(curl --noproxy '*' --silent --show-error --max-time 10 \
      -o /dev/null -w '%{http_code}' http://127.0.0.1:3100/ready)" || body="000"
    code="$body"
    if [[ "$code" == "200" ]]; then return 0; fi
    if [[ "$attempt" != "3" ]]; then sleep 2; fi
  done
  echo "Loki nao ficou pronto apos 3 consultas: HTTP $code"
  echo "Resposta do /ready (diagnostico, ate 25 linhas):"
  curl --noproxy '*' --silent --show-error --max-time 10 \
    http://127.0.0.1:3100/ready | head -n 25 || true
  echo "Investigue: docker compose logs --tail=100 loki; docker inspect e /ring."
  return 1
}
for endpoint in "9090 /-/healthy" "9090 /-/ready" "9093 /-/healthy" \
 "3100 /ready" "3001 /api/health" "8082 /" "9100 /metrics" "18080 /metrics"; do
  read -r port route <<<"$endpoint"
  if [[ "$port" == "3100" ]]; then
    run "Observabilidade $port$route (200, com diagnostico)" loki_ready
  else
    run "Observabilidade $port$route (200)" local_status "$port" "$route"
  fi
done
run "Prometheus: targets obrigatorios UP" python3 -c '
import json,urllib.request,sys
o=urllib.request.build_opener(urllib.request.ProxyHandler({}))
with o.open("http://127.0.0.1:9090/api/v1/targets",timeout=10) as r: x=json.load(r)
ts=x["data"]["activeTargets"]
wanted={"prometheus","node-exporter","cadvisor","frontend","auth-service","accounts-api","payments-service"}
present={t.get("labels",{}).get("job") for t in ts}
down=[t.get("labels",{}).get("job") for t in ts if t.get("health")!="up"]
print("targets=",len(ts),"missing=",sorted(wanted-present),"down=",down[:12])
sys.exit(bool(wanted-present or down))
'
run "Prometheus: validacao config com promtool" compose exec -T prometheus \
 promtool check config /etc/prometheus/prometheus.yml

section "10/12 - Grafana: datasources provisionados"
run "Grafana: Prometheus/Loki/Zabbix UIDs (credenciais nao exibidas)" python3 -c '
import base64,json,urllib.request,sys
d={}
for line in open("infra/.env"):
 if line.strip().startswith("#") or "=" not in line:continue
 k,v=line.split("=",1);d[k.strip()]=v.strip().strip(chr(34)+chr(39))
user=d.get("GRAFANA_ADMIN_USER","");pwd=d.get("GRAFANA_ADMIN_PASSWORD","")
assert user and pwd,"Credenciais Grafana ausentes"
auth=base64.b64encode((user+":"+pwd).encode()).decode()
req=urllib.request.Request("http://127.0.0.1:3001/api/datasources",headers={"Authorization":"Basic "+auth})
o=urllib.request.build_opener(urllib.request.ProxyHandler({}))
with o.open(req,timeout=10) as res: a=json.load(res)
uids={x.get("uid") for x in a}; missing={"prometheus","loki","zabbix"}-uids
print("UIDs:",sorted(str(x) for x in uids),"ausentes:",sorted(missing))
sys.exit(bool(missing))
'

section "11/12 - Zabbix: API, monitoramento do MariaDB"
run "Zabbix API + host bank-db-mariadb + template MySQL" python3 -c '
import json,urllib.request
d={}
for line in open("infra/.env"):
 if line.strip().startswith("#") or "=" not in line:continue
 k,v=line.split("=",1);d[k.strip()]=v.strip().strip(chr(34)+chr(39))
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def rpc(method,params,token=None):
 hdr={"Content-Type":"application/json-rpc"}
 if token:hdr["Authorization"]="Bearer "+token
 data=json.dumps({"jsonrpc":"2.0","method":method,"params":params,"id":1}).encode()
 req=urllib.request.Request("http://127.0.0.1:8082/api_jsonrpc.php",data=data,headers=hdr)
 with op.open(req,timeout=12) as r: res=json.load(r)
 if "error" in res:raise ValueError("Erro Zabbix em "+method)
 return res["result"]
print("API:",rpc("apiinfo.version",[]))
pwd=d.get("ZABBIX_ADMIN_PASSWORD","")
if not pwd:raise ValueError("Senha Zabbix ausente")
tok=rpc("user.login",{"username":"Admin","password":pwd})
hosts=rpc("host.get",{"output":["hostid","status"],"filter":{"host":["bank-db-mariadb"]},"selectParentTemplates":["host","name"]},tok)
assert hosts and str(hosts[0].get("status"))=="0","Host MySQL indisponivel"
templates={v.get("host") for v in hosts[0].get("parentTemplates",[])}
assert "MySQL by Zabbix agent 2" in templates,"Template MySQL ausente"
print("Host MariaDB habilitado com template esperado")
'

section "12/12 - Recursos do host e testes backend opcionais"
if command -v ss >/dev/null 2>&1; then
  run "HTTPS 443 escutando em loopback" bash -c \
   "ss -ltn | grep -Eq '(127[.]0[.]0[.]1|\\[::1\\]):443[[:space:]]'"
fi
if command -v df >/dev/null 2>&1; then df -h . | tail -n 1; fi
if command -v free >/dev/null 2>&1; then free -h | head -n 3; fi
if [[ "$DEEP" == 1 ]]; then
  TEMP_PROJECT="cjbank-audit-$$"
  test_compose() { docker_cmd compose -p "$TEMP_PROJECT" -f infra/docker-compose.test.yml "$@"; }
  run "Backend integrado contra MariaDB TEMPORARIO em tmpfs" \
    test_compose up --build --abort-on-container-exit --exit-code-from backend-tests
  if test_compose down --remove-orphans >/dev/null 2>&1; then
    mark PASS "Containers de teste temporarios removidos"
  else
    mark WARN "Nao foi possivel limpar todos os containers de teste temporarios"
  fi
else
  mark SKIP "Suite backend integrada isolada nao executada. Use CJ_DEEP=1."
fi
printf '\n=========== RESULTADO FINAL ===========\n'
printf 'PASS: %s | FAIL: %s | WARN: %s | SKIP: %s\n' "$PASS" "$FAIL" "$WARN" "$SKIP"
printf 'Relatorio: %s\nResumo: %s\n' "$REPORT" "$TSV"
printf 'Nao foram testados: GUI Firefox interativa, ataques, flood, transacoes reais ou disaster recovery.\n'
if (( FAIL > 0 )); then exit 1; fi
exit 0
