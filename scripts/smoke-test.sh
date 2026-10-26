#!/usr/bin/env bash
# Smoke test ponta a ponta da stack no ar (gateway -> servicos -> Postgres), usando so curl e python3.
#
#   cd infra && docker compose up -d --build        # suba o ambiente antes
#   scripts/smoke-test.sh [URL_DO_GATEWAY]           # padrao: http://localhost:8080
#
# Cria um cliente NOVO (nao altera os de seed) e percorre: cadastro -> login -> saldo ->
# lookup -> transferencia -> pagamento -> extrato -> comprovante; verifica que /health e /metrics ficam internos.
# Sai com codigo != 0 no primeiro passo que divergir.
set -euo pipefail

BASE="${1:-http://localhost:8080}"
USER_NAME="smoke_$(date +%s)_$RANDOM"
PASS="senhaSegura123"
fail=0

step() { printf '\n==> %s\n' "$1"; }
ok()   { printf '    ok: %s\n' "$1"; }
die()  { printf '    FALHOU: %s\n' "$1" >&2; exit 1; }

json() { python3 -c "import sys,json; d=json.load(sys.stdin); print($1)"; }

# curl que devolve "corpo\nSTATUS"
call() {
  curl -sS -w '\n%{http_code}' "$@"
}
body_of()   { sed '$d'; }
status_of() { tail -n1; }

step "gateway e portal respondem"
out=$(call "$BASE/")
[ "$(echo "$out" | status_of)" = 200 ] || die "portal/gateway: $(echo "$out" | status_of)"
ok "portal/gateway"

step "cadastro de cliente novo"
out=$(call -X POST "$BASE/api/auth/signup" -H 'content-type: application/json' \
  -d "{\"fullName\":\"Cliente Smoke\",\"username\":\"$USER_NAME\",\"password\":\"$PASS\"}")
[ "$(echo "$out" | status_of)" = 201 ] || die "signup: $(echo "$out" | status_of) $(echo "$out" | body_of)"
ACCOUNT=$(echo "$out" | body_of | json "d['account']['accountNumber']")
ok "conta criada: $ACCOUNT"

step "login"
out=$(call -X POST "$BASE/api/auth/login" -H 'content-type: application/json' \
  -d "{\"username\":\"$USER_NAME\",\"password\":\"$PASS\"}")
[ "$(echo "$out" | status_of)" = 200 ] || die "login: $(echo "$out" | status_of) $(echo "$out" | body_of)"
TOKEN=$(echo "$out" | body_of | json "d['token']")
ok "token recebido"

step "login com senha errada deve ser 401"
out=$(call -X POST "$BASE/api/auth/login" -H 'content-type: application/json' -d "{\"username\":\"$USER_NAME\",\"password\":\"errada\"}")
[ "$(echo "$out" | status_of)" = 401 ] || die "esperava 401, veio $(echo "$out" | status_of)"
ok "401 credenciais invalidas"

AUTH=(-H "Authorization: Bearer $TOKEN")

step "saldo do cliente novo = 0"
out=$(call "${AUTH[@]}" "$BASE/api/accounts/balance/me")
[ "$(echo "$out" | status_of)" = 200 ] || die "balance: $(echo "$out" | body_of)"
[ "$(echo "$out" | body_of | json "d['balanceCents']")" = 0 ] || die "saldo inicial deveria ser 0"
ok "saldo 0"

step "lookup do destinatario (cliente2 por e-mail)"
out=$(call "${AUTH[@]}" "$BASE/api/accounts/lookup/cliente2%40aurora.test")
[ "$(echo "$out" | status_of)" = 200 ] || die "lookup: $(echo "$out" | body_of)"
ok "$(echo "$out" | body_of | json "d['accountNumber'] + ' / ' + d['holderName']")"

step "transferencia sem saldo deve ser 422"
out=$(call -X POST "${AUTH[@]}" -H 'content-type: application/json' -H "Idempotency-Key: smoke-$(date +%s%N)-$RANDOM" "$BASE/api/accounts/transfers" \
  -d '{"destIdentifier":"00002-2","amountCents":100}')
[ "$(echo "$out" | status_of)" = 422 ] || die "esperava 422, veio $(echo "$out" | status_of): $(echo "$out" | body_of)"
ok "422 saldo insuficiente"

step "cliente1 (seed) transfere para o cliente novo e paga uma conta"
T1=$(call -X POST "$BASE/api/auth/login" -H 'content-type: application/json' \
  -d '{"username":"cliente1","password":"teste123"}' | body_of | json "d['token']")
out=$(call -X POST -H "Authorization: Bearer $T1" -H 'content-type: application/json' -H "Idempotency-Key: smoke-$(date +%s%N)-$RANDOM" "$BASE/api/accounts/transfers" \
  -d "{\"destIdentifier\":\"$ACCOUNT\",\"amountCents\":1500}")
[ "$(echo "$out" | status_of)" = 201 ] || die "transferencia: $(echo "$out" | body_of)"
TX=$(echo "$out" | body_of | json "d['transactionId']")
ok "transacao #$TX"

out=$(call -X POST "${AUTH[@]}" -H 'content-type: application/json' -H "Idempotency-Key: smoke-$(date +%s%N)-$RANDOM" "$BASE/api/payments/create" \
  -d '{"billerName":"Companhia de Agua (smoke)","amountCents":400}')
[ "$(echo "$out" | status_of)" = 201 ] || die "pagamento: $(echo "$out" | status_of) $(echo "$out" | body_of)"
ok "pagamento #$(echo "$out" | body_of | json "d['transactionId']")"

step "saldo = 1500 - 400 e extrato com 2 itens"
out=$(call "${AUTH[@]}" "$BASE/api/accounts/balance/me")
[ "$(echo "$out" | body_of | json "d['balanceCents']")" = 1100 ] || die "saldo esperado 1100"
out=$(call "${AUTH[@]}" "$BASE/api/accounts/transactions")
[ "$(echo "$out" | body_of | json "d['total']")" = 2 ] || die "extrato deveria ter 2 itens"
ok "saldo e extrato corretos"

step "comprovante: dono ve (200), terceiro nao (404)"
[ "$(call "${AUTH[@]}" "$BASE/api/accounts/transactions/$TX" | status_of)" = 200 ] || die "dono deveria ver o comprovante"
T3=$(call -X POST "$BASE/api/auth/login" -H 'content-type: application/json' \
  -d '{"username":"cliente3","password":"teste123"}' | body_of | json "d['token']")
[ "$(call -H "Authorization: Bearer $T3" "$BASE/api/accounts/transactions/$TX" | status_of)" = 404 ] || die "terceiro deveria receber 404"
ok "isolamento entre clientes"

step "sem token = 401; rota inexistente = 404 em JSON"
[ "$(call "$BASE/api/accounts/balance/me" | status_of)" = 401 ] || die "sem token deveria ser 401"
out=$(call "$BASE/api/accounts/nao-existe")
[ "$(echo "$out" | status_of)" = 404 ] || die "rota inexistente deveria ser 404"
ok "$(echo "$out" | body_of)"

step "health e metricas nao sao expostos pelo gateway"
for svc in auth accounts payments; do
  for endpoint in health metrics; do
    out=$(call "$BASE/api/$svc/$endpoint")
    [ "$(echo "$out" | status_of)" = 404 ] || die "$BASE/api/$svc/$endpoint deveria retornar 404"
  done
  ok "$svc"
done

printf '\nSMOKE TEST OK\n'
exit $fail
