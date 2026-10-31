#!/usr/bin/env bash
set -Eeuo pipefail

# CJ Bank — validação ponta a ponta Frontend -> Gateway -> Backend -> MariaDB.
#
# Executar na raiz:
#   bash scripts/validate-e2e.sh
#
# Opcional:
#   BASE_URL=http://127.0.0.1:8090 bash scripts/validate-e2e.sh
#
# Usa um usuário E2E único, não movimenta saldo de clientes seed e remove ao
# final os registros pertencentes exclusivamente ao usuário criado.
# Não executa down, down -v, prune, migrações nem reinicia a stack.
#
# Requisitos: stack principal no ar, infra/.env, Docker Compose, curl e Python 3.

ROOT="$(cd "$(dirname "$BASH_SOURCE[0]")/.." && pwd)"
cd "$ROOT"

BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"
BASE_URL="${BASE_URL%/}"
CONNECT_TIMEOUT="${CONNECT_TIMEOUT:-3}"
REQUEST_TIMEOUT="${REQUEST_TIMEOUT:-10}"
MAX_WAIT="${MAX_WAIT:-120}"
STAMP="$(date +%Y%m%d_%H%M%S)"
REPORT="${REPORT:-/tmp/cj-bank-e2e-$STAMP.log}"

PASS_COUNT=0
FAIL_COUNT=0
HTTP_CODE=""
TEST_USERNAME="e2e_${STAMP//[^0-9]/}_$RANDOM$RANDOM"
TEST_PASSWORD="E2e-$STAMP-$RANDOM-Validacao!"
TEST_DATA_MAY_EXIST=0
BODY_FILE=""
PAYLOAD_FILE=""
CURL_ERROR_FILE=""
AUTH_CONFIG_FILE=""
AUTH_BAD_CONFIG_FILE=""
DOCKER=()
COMPOSE=()

mkdir -p "$(dirname "$REPORT")"
touch "$REPORT"
exec > >(tee -a "$REPORT") 2>&1

say() { printf '%s\n' "$*"; }

pass() {
  PASS_COUNT=$((PASS_COUNT + 1))
  say "PASS: $*"
}

fail() {
  FAIL_COUNT=$((FAIL_COUNT + 1))
  say "FAIL: $*"
  exit 1
}

body_excerpt() {
  python3 -c 'import pathlib,sys; print(pathlib.Path(sys.argv[1]).read_text(errors="replace")[:350].replace("\n"," "))' "$BODY_FILE" 2>/dev/null || true
}

request() {
  local response_code
  : >"$BODY_FILE"
  : >"$CURL_ERROR_FILE"

  if ! response_code="$(
    curl --silent --show-error \
      --connect-timeout "$CONNECT_TIMEOUT" \
      --max-time "$REQUEST_TIMEOUT" \
      --output "$BODY_FILE" \
      --write-out '%{http_code}' \
      "$@" 2>"$CURL_ERROR_FILE"
  )"; then
    say "curl: $(cat "$CURL_ERROR_FILE" 2>/dev/null || true)"
    return 1
  fi

  HTTP_CODE="$response_code"
}

expect_status() {
  local label="$1" expected="$2"
  shift 2

  if ! request "$@"; then
    fail "$label — sem resposta HTTP em $BASE_URL"
  fi

  if [[ "$HTTP_CODE" != "$expected" ]]; then
    fail "$label — HTTP esperado $expected, recebido $HTTP_CODE; corpo: $(body_excerpt)"
  fi

  pass "$label (HTTP $HTTP_CODE)"
}

json_value() {
  local field_path="$1"
  python3 -c '
import json, sys
obj = json.load(sys.stdin)
for part in sys.argv[1].split("."):
    if not isinstance(obj, dict) or part not in obj:
        raise SystemExit(f"campo JSON ausente: {sys.argv[1]}")
    obj = obj[part]
if obj is None:
    raise SystemExit(f"campo JSON nulo: {sys.argv[1]}")
print(obj)
' "$field_path" <"$BODY_FILE"
}

assert_json_field() {
  local label="$1" field_path="$2" expected="$3" actual
  if ! actual="$(json_value "$field_path" 2>/dev/null)"; then
    fail "$label — JSON inválido ou campo $field_path ausente; corpo: $(body_excerpt)"
  fi
  if [[ "$actual" != "$expected" ]]; then
    fail "$label — $field_path esperado '$expected', recebido '$actual'"
  fi
  pass "$label"
}

db_query() {
  # A senha root fica dentro do container: não é impressa nem passada como
  # argumento de processo no host.
  "${COMPOSE[@]}" exec -T db sh -ec '
    export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"
    exec mariadb --protocol=socket -uroot \
      --database="$MARIADB_DATABASE" --batch --skip-column-names
  ' <<<"$1"
}

cleanup_test_user() {
  local sql remaining
  [[ "$TEST_DATA_MAY_EXIST" == "1" ]] || return 0

  say ""
  say "==> Limpando somente os dados E2E do usuário $TEST_USERNAME"

  # Username gerado pelo script, composto apenas por letras/números/underscore.
  # As linhas dependentes são removidas primeiro para respeitar as FKs.
  sql="
SET @e2e_customer_id := (SELECT customer_id FROM users WHERE username='$TEST_USERNAME' LIMIT 1);
SET @e2e_user_id := (SELECT id FROM users WHERE username='$TEST_USERNAME' LIMIT 1);
SET @e2e_account_id := (SELECT id FROM accounts WHERE customer_id=@e2e_customer_id LIMIT 1);

DELETE FROM transactions
 WHERE @e2e_account_id IS NOT NULL
   AND (source_account_id=@e2e_account_id OR dest_account_id=@e2e_account_id);
DELETE FROM scheduled_transfers
 WHERE customer_id=@e2e_customer_id
    OR source_account_id=@e2e_account_id
    OR dest_account_id=@e2e_account_id;
DELETE FROM pix_keys WHERE account_id=@e2e_account_id;
DELETE FROM payment_cards WHERE account_id=@e2e_account_id;
DELETE FROM phone_verification_challenges WHERE customer_id=@e2e_customer_id;
DELETE FROM account_preferences WHERE customer_id=@e2e_customer_id;
DELETE FROM account_security_settings WHERE customer_id=@e2e_customer_id;
DELETE FROM auth_sessions WHERE user_id=@e2e_user_id OR customer_id=@e2e_customer_id;
DELETE FROM auth_access_events
 WHERE username='$TEST_USERNAME'
    OR user_id=@e2e_user_id
    OR customer_id=@e2e_customer_id;
DELETE FROM users WHERE id=@e2e_user_id;
DELETE FROM accounts WHERE id=@e2e_account_id;
DELETE FROM customers WHERE id=@e2e_customer_id;
"

  if ! db_query "$sql" >/dev/null; then
    say "FAIL: limpeza SQL do usuário temporário não foi concluída."
    return 1
  fi

  if ! remaining="$(db_query "SELECT COUNT(*) FROM users WHERE username='$TEST_USERNAME';")"; then
    say "FAIL: não foi possível confirmar a limpeza do usuário temporário."
    return 1
  fi

  if [[ "$remaining" != "0" ]]; then
    say "FAIL: o usuário temporário ainda existe no MariaDB."
    return 1
  fi

  say "PASS: usuário, conta, eventos de autenticação e dados relacionados removidos."
  return 0
}

finish() {
  local rc=$?
  trap - EXIT
  set +e

  if ! cleanup_test_user; then
    FAIL_COUNT=$((FAIL_COUNT + 1))
    rc=1
  elif [[ "$TEST_DATA_MAY_EXIST" == "1" ]]; then
    PASS_COUNT=$((PASS_COUNT + 1))
  fi

  [[ -n "$BODY_FILE" ]] && rm -f "$BODY_FILE"
  [[ -n "$PAYLOAD_FILE" ]] && rm -f "$PAYLOAD_FILE"
  [[ -n "$CURL_ERROR_FILE" ]] && rm -f "$CURL_ERROR_FILE"
  [[ -n "$AUTH_CONFIG_FILE" ]] && rm -f "$AUTH_CONFIG_FILE"
  [[ -n "$AUTH_BAD_CONFIG_FILE" ]] && rm -f "$AUTH_BAD_CONFIG_FILE"

  say ""
  say "=============================================================="
  say "CJ BANK — RESULTADO DA VALIDAÇÃO E2E"
  say "PASS: $PASS_COUNT"
  say "FAIL: $FAIL_COUNT"
  say "Relatório: $REPORT"
  if [[ "$rc" == "0" && "$FAIL_COUNT" == "0" ]]; then
    say "RESULTADO: FLUXO FRONTEND -> BACKEND -> MARIADB VALIDADO"
  else
    say "RESULTADO: VALIDAÇÃO FALHOU — consulte a primeira ocorrência FAIL"
  fi
  say "=============================================================="

  exit "$rc"
}
trap finish EXIT

# ---------------------------------------------------------------------------
# Pré-requisitos: não inicia, derruba, recria ou limpa a stack principal.
# ---------------------------------------------------------------------------
[[ -f infra/docker-compose.yml ]] || { say "ERRO: execute a partir de uma cópia válida do repositório."; exit 2; }
[[ -f infra/.env ]] || { say "ERRO: infra/.env não encontrado; o Compose precisa dele."; exit 2; }
command -v curl >/dev/null 2>&1 || { say "ERRO: curl não está instalado."; exit 2; }
command -v python3 >/dev/null 2>&1 || { say "ERRO: python3 não está instalado."; exit 2; }
command -v docker >/dev/null 2>&1 || { say "ERRO: Docker não está instalado."; exit 2; }

if docker info >/dev/null 2>&1; then
  DOCKER=(docker)
else
  command -v sudo >/dev/null 2>&1 || { say "ERRO: sem acesso ao Docker e sudo indisponível."; exit 2; }
  sudo -v
  sudo docker info >/dev/null || { say "ERRO: Docker não está acessível."; exit 2; }
  DOCKER=(sudo docker)
fi

COMPOSE=("${DOCKER[@]}" compose --env-file "$ROOT/infra/.env" -f "$ROOT/infra/docker-compose.yml")

BODY_FILE="$(mktemp)"
PAYLOAD_FILE="$(mktemp)"
CURL_ERROR_FILE="$(mktemp)"
chmod 600 "$BODY_FILE" "$PAYLOAD_FILE" "$CURL_ERROR_FILE"

say "=============================================================="
say "CJ BANK — VALIDAÇÃO EXTREMA DE COMUNICAÇÃO E2E"
say "Data: $(date --iso-8601=seconds)"
say "Raiz: $ROOT"
say "Entrada pública: $BASE_URL"
say "Relatório: $REPORT"
say "Usuário temporário: $TEST_USERNAME"
say "Nenhum saldo seed será movimentado; a limpeza é automática."
say "=============================================================="

for service in db firewall gateway frontend auth-service accounts-api payments-service; do
  ids="$("${COMPOSE[@]}" ps -q "$service" 2>/dev/null || true)"
  [[ -n "$ids" ]] || fail "serviço '$service' não possui container ativo; suba a stack antes."
  pass "container disponível: $service"
done

# Aguarda a borda ficar pronta sem usar a variável reservada 'status' do zsh.
say ""
say "==> Aguardando a borda HTTP ficar pronta"
ready=0
for attempt in $(seq 1 "$MAX_WAIT"); do
  http_status="$(curl --silent --output /dev/null --connect-timeout 2 --max-time 4 \
    --write-out '%{http_code}' "$BASE_URL/" 2>/dev/null || true)"
  if [[ "$http_status" == "200" ]]; then
    ready=1
    break
  fi
  if (( attempt % 15 == 0 )); then
    say "Aguardando frontend/gateway/firewall: HTTP $http_status ($attempt/$MAX_WAIT)"
  fi
  sleep 1
done
[[ "$ready" == "1" ]] || fail "a borda não retornou HTTP 200 em $MAX_WAIT segundos."
pass "frontend acessível pela borda HTTP"

# ---------------------------------------------------------------------------
# 1. Frontend: páginas e recursos locais referenciados pelo HTML.
# ---------------------------------------------------------------------------
say ""
say "==> Frontend: HTML e arquivos estáticos"
if ! python3 - "$BASE_URL" <<'PYFRONT'
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
import sys

base = sys.argv[1].rstrip("/") + "/"
pages = [
    "/", "/login.html", "/cadastro.html", "/dashboard.html", "/conta.html",
    "/transferencias.html", "/pix.html", "/pagamentos.html", "/perfil.html",
]
asset_count = 0
errors = []

class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        tag = tag.lower()
        if tag == "script" and attrs.get("src"):
            self.urls.append(attrs["src"])
        elif tag == "img" and attrs.get("src"):
            self.urls.append(attrs["src"])
        elif tag in {"source", "video", "audio"} and attrs.get("src"):
            self.urls.append(attrs["src"])
        elif tag == "link" and attrs.get("href"):
            rel = set((attrs.get("rel") or "").lower().split())
            if rel.intersection({"stylesheet", "icon", "manifest", "preload"}):
                self.urls.append(attrs["href"])

def get(url):
    req = Request(url, headers={"User-Agent": "CJ-Bank-E2E-Validator/1.0"})
    with urlopen(req, timeout=10) as response:
        return response.status, response.read()

for page in pages:
    page_url = urljoin(base, page.lstrip("/") if page != "/" else "")
    try:
        status, body = get(page_url)
        if status != 200 or b"<html" not in body.lower():
            errors.append(f"{page}: esperava HTML HTTP 200; veio {status}")
            continue
        parser = Assets()
        parser.feed(body.decode("utf-8", errors="replace"))
        print(f"PASS: página {page}")
        for raw in parser.urls:
            target = urljoin(page_url, raw)
            parts = urlsplit(target)
            if parts.scheme not in {"http", "https"}:
                continue
            if parts.netloc != urlsplit(base).netloc:
                continue
            try:
                code, content = get(target)
                if code != 200 or not content:
                    errors.append(f"recurso local {raw!r} referenciado por {page}: HTTP {code}, bytes={len(content)}")
                else:
                    asset_count += 1
            except (HTTPError, URLError, TimeoutError, OSError) as exc:
                errors.append(f"recurso local {raw!r} referenciado por {page}: {exc}")
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        errors.append(f"página {page}: {exc}")

for error in errors:
    print("FAIL:", error)

print(f"Resumo frontend: {len(pages)} páginas solicitadas; {asset_count} recursos locais carregados.")
sys.exit(1 if errors else 0)
PYFRONT
then
  fail "HTML/recursos locais do frontend"
fi
pass "páginas e recursos locais do frontend"

# ---------------------------------------------------------------------------
# 2. Backend pela mesma entrada HTTP usada pelo navegador. Auth e Accounts
# executam SELECT 1 no MariaDB durante o healthcheck.
# ---------------------------------------------------------------------------
say ""
say "==> Roteamento público e healthchecks"
expect_status "Auth API via firewall/gateway" "200" "$BASE_URL/api/auth/health"
assert_json_field "Auth API ligada ao MariaDB" "status" "ok"

expect_status "Accounts API via firewall/gateway" "200" "$BASE_URL/api/accounts/health"
assert_json_field "Accounts API ligada ao MariaDB" "status" "ok"

expect_status "Payments service via firewall/gateway" "200" "$BASE_URL/api/payments/health"
assert_json_field "Payments service saudável" "status" "ok"

expect_status "Rota protegida sem JWT rejeita o acesso" "401" "$BASE_URL/api/accounts/balance/me"
expect_status "Métricas internas não são públicas" "404" "$BASE_URL/api/accounts/metrics"
expect_status "Rota inexistente não cai no frontend" "404" "$BASE_URL/api/rota-e2e-inexistente"

# ---------------------------------------------------------------------------
# 3. Cadastro e login reais; leitura cruzada no Accounts API e no MariaDB.
# ---------------------------------------------------------------------------
say ""
say "==> Fluxo real de autenticação e persistência"
TEST_DATA_MAY_EXIST=1

python3 - "$TEST_USERNAME" "$TEST_PASSWORD" >"$PAYLOAD_FILE" <<'PYSIGNUP'
import json, sys
print(json.dumps({
    "fullName": "Cliente Temporario E2E",
    "username": sys.argv[1],
    "password": sys.argv[2],
}, ensure_ascii=False))
PYSIGNUP

SPOOFED_IP="198.51.100.123"
expect_status "Cadastro cria usuário e conta no backend" "201" \
  -X POST -H 'Content-Type: application/json' -H "X-Real-IP: $SPOOFED_IP" \
  --data-binary "@$PAYLOAD_FILE" "$BASE_URL/api/auth/signup"

CUSTOMER_ID="$(json_value customer.id)" || fail "cadastro não devolveu customer.id"
ACCOUNT_NUMBER="$(json_value account.accountNumber)" || fail "cadastro não devolveu account.accountNumber"
[[ "$CUSTOMER_ID" =~ ^[0-9]+$ ]] || fail "customer.id não é numérico"
[[ -n "$ACCOUNT_NUMBER" ]] || fail "número da conta veio vazio"
pass "resposta de cadastro contém titular e número de conta"

python3 - "$TEST_USERNAME" "$TEST_PASSWORD" >"$PAYLOAD_FILE" <<'PYLOGIN'
import json, sys
print(json.dumps({"username": sys.argv[1], "password": sys.argv[2]}))
PYLOGIN

expect_status "Login aceita as credenciais recém-criadas" "200" \
  -X POST -H 'Content-Type: application/json' --data-binary "@$PAYLOAD_FILE" \
  "$BASE_URL/api/auth/login"

TOKEN="$(json_value token)" || fail "login não devolveu JWT"
[[ -n "$TOKEN" ]] || fail "JWT vazio"
AUTH_CONFIG_FILE="$(mktemp)"
chmod 600 "$AUTH_CONFIG_FILE"
printf 'header = "Authorization: Bearer %s"\n' "$TOKEN" >"$AUTH_CONFIG_FILE"
unset TOKEN
pass "JWT criado; configuração temporária protegida com permissão 0600"

python3 - "$TEST_USERNAME" >"$PAYLOAD_FILE" <<'PYWRONG'
import json, sys
print(json.dumps({"username": sys.argv[1], "password": "senha-errada-intencional"}))
PYWRONG
expect_status "Senha incorreta é rejeitada" "401" \
  -X POST -H 'Content-Type: application/json' --data-binary "@$PAYLOAD_FILE" \
  "$BASE_URL/api/auth/login"

expect_status "Perfil consulta titular pela Accounts API" "200" \
  --config "$AUTH_CONFIG_FILE" "$BASE_URL/api/accounts/me"

expect_status "Saldo inicial é consultado no MariaDB" "200" \
  --config "$AUTH_CONFIG_FILE" "$BASE_URL/api/accounts/balance/me"
assert_json_field "Conta recém-criada começa com saldo zero" "balanceCents" "0"

DB_ROW="$(db_query "SELECT CONCAT(u.customer_id, '|', a.id, '|', a.balance_cents) FROM users u JOIN accounts a ON a.customer_id=u.customer_id WHERE u.username='$TEST_USERNAME' LIMIT 1;")" \
  || fail "não foi possível ler o cadastro criado no MariaDB"
[[ -n "$DB_ROW" ]] || fail "cadastro respondeu sucesso, mas não existe no MariaDB"
IFS='|' read -r DB_CUSTOMER_ID DB_ACCOUNT_ID DB_BALANCE <<<"$DB_ROW"
[[ "$DB_CUSTOMER_ID" == "$CUSTOMER_ID" ]] || fail "customer.id da API diverge do MariaDB"
[[ "$DB_BALANCE" == "0" ]] || fail "saldo persistido inicial não é zero"
pass "mesmo titular/conta confirmado diretamente no MariaDB"

# A firewall deve substituir um X-Real-IP forjado pelo endereço de origem;
# o gateway deve preservar esse valor, e nunca gravar o IP do próprio proxy.
RECORDED_IP="$(db_query "SELECT COALESCE(ip_address, '') FROM auth_access_events WHERE username='$TEST_USERNAME' AND event_type='signup' ORDER BY id DESC LIMIT 1;")" \
  || fail "não foi possível consultar o IP registrado no evento de cadastro"
[[ -n "$RECORDED_IP" ]] || fail "evento de cadastro não registrou o IP de origem"
[[ "$RECORDED_IP" != "$SPOOFED_IP" ]] || fail "o X-Real-IP enviado pelo cliente foi aceito sem sobrescrita"

FIREWALL_ID="$("${COMPOSE[@]}" ps -q firewall | head -n 1)"
[[ -n "$FIREWALL_ID" ]] || fail "não foi possível localizar o container da firewall"
FIREWALL_IPS="$("${DOCKER[@]}" inspect --format '{{range .NetworkSettings.Networks}}{{println .IPAddress}}{{end}}' "$FIREWALL_ID")"
while IFS= read -r firewall_ip; do
  [[ -n "$firewall_ip" ]] || continue
  [[ "$RECORDED_IP" != "$firewall_ip" ]] || fail "o IP gravado pertence ao container da firewall ($firewall_ip), não ao cliente"
done <<<"$FIREWALL_IPS"
pass "IP de origem preservado através da firewall e gateway; spoofing e IP do proxy rejeitados"

# ---------------------------------------------------------------------------
# 4. Payments -> Accounts -> MariaDB. O saldo zero deve produzir 422 sem
# alterar nenhum usuário seed ou criar saldo negativo.
# ---------------------------------------------------------------------------
say ""
say "==> Caminho interno payments-service -> accounts-api -> MariaDB"
printf '%s' '{"billerName":"E2E - teste sem saldo","amountCents":1}' >"$PAYLOAD_FILE"
expect_status "Pagamento sem saldo chega ao ledger e é recusado" "422" \
  --config "$AUTH_CONFIG_FILE" -X POST -H 'Content-Type: application/json' \
  --data-binary "@$PAYLOAD_FILE" "$BASE_URL/api/payments/create"

if ! python3 - "$BODY_FILE" <<'PYPAY'
import json, sys
body = json.load(open(sys.argv[1], encoding="utf-8"))
error = str(body.get("error", "")).lower()
if "saldo insuficiente" not in error:
    print(f"FAIL: erro esperado de saldo insuficiente; resposta: {body}")
    raise SystemExit(1)
print("PASS: resposta de negócio preservada pelo payments-service.")
PYPAY
then
  fail "payments-service não preservou o erro esperado do accounts-api"
fi
pass "payments-service comunicou-se com accounts-api e propagou resultado de negócio"

expect_status "Saldo continua íntegro após pagamento recusado" "200" \
  --config "$AUTH_CONFIG_FILE" "$BASE_URL/api/accounts/balance/me"
assert_json_field "Nenhum saldo foi debitado" "balanceCents" "0"

# ---------------------------------------------------------------------------
# 5. CRUD Pix temporário: gravação, leitura e exclusão através da API.
# ---------------------------------------------------------------------------
say ""
say "==> Escrita, leitura e exclusão de chave Pix"
printf '%s' '{"keyType":"random"}' >"$PAYLOAD_FILE"
expect_status "Criar chave Pix de teste" "201" \
  --config "$AUTH_CONFIG_FILE" -X POST -H 'Content-Type: application/json' \
  --data-binary "@$PAYLOAD_FILE" "$BASE_URL/api/pix/keys"

PIX_ID="$(json_value id)" || fail "criação Pix não devolveu id"
[[ "$PIX_ID" =~ ^[0-9]+$ ]] || fail "id da chave Pix não é numérico"
pass "chave Pix criada com identificador válido"

expect_status "Ler lista de chaves via Accounts API" "200" \
  --config "$AUTH_CONFIG_FILE" "$BASE_URL/api/pix/keys"
if ! python3 - "$PIX_ID" "$BODY_FILE" <<'PIPIX'
import json, sys
target = int(sys.argv[1])
body = json.load(open(sys.argv[2], encoding="utf-8"))
if not any(isinstance(row, dict) and row.get("id") == target for row in body.get("items", [])):
    print("FAIL: a chave recém-criada não apareceu na lista.")
    raise SystemExit(1)
print("PASS: leitura encontrou a mesma chave recém-criada.")
PIPIX
then
  fail "chave Pix não foi persistida/recuperada"
fi
pass "chave Pix persistida e recuperada"

expect_status "Excluir a chave Pix temporária" "204" \
  --config "$AUTH_CONFIG_FILE" -X DELETE "$BASE_URL/api/pix/keys/$PIX_ID"

expect_status "Confirmar que a chave Pix foi removida" "200" \
  --config "$AUTH_CONFIG_FILE" "$BASE_URL/api/pix/keys"
if ! python3 - "$PIX_ID" "$BODY_FILE" <<'PIPIXREMOVED'
import json, sys
target = int(sys.argv[1])
body = json.load(open(sys.argv[2], encoding="utf-8"))
if any(isinstance(row, dict) and row.get("id") == target for row in body.get("items", [])):
    print("FAIL: a chave Pix ainda aparece após o DELETE.")
    raise SystemExit(1)
print("PASS: chave removida da leitura subsequente.")
PIPIXREMOVED
then
  fail "a chave Pix ainda existe após DELETE"
fi
pass "ciclo Pix create -> read -> delete confirmado"

# ---------------------------------------------------------------------------
# 6. Token adulterado não pode acessar dados privados.
# ---------------------------------------------------------------------------
AUTH_BAD_CONFIG_FILE="$(mktemp)"
chmod 600 "$AUTH_BAD_CONFIG_FILE"
printf 'header = "Authorization: Bearer token-invalido-e2e"\n' >"$AUTH_BAD_CONFIG_FILE"
expect_status "JWT inválido é rejeitado" "401" \
  --config "$AUTH_BAD_CONFIG_FILE" "$BASE_URL/api/accounts/balance/me"
rm -f "$AUTH_BAD_CONFIG_FILE"
AUTH_BAD_CONFIG_FILE=""
pass "contrato de autenticação negativa validado"

say ""
say "Validações funcionais concluídas. A limpeza do usuário de teste ocorrerá automaticamente."
