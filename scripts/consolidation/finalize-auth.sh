# Explicit maintenance window for auth replicas only. Preserve prior image.
auth_metrics_runtime_check(){
  local -a ids
  mapfile -t ids < <(main_dc ps -q auth-service)
  (( ${#ids[@]} >= 2 )) || return 1
  local id
  for id in "${ids[@]}"; do
    [[ $(docker inspect "$id" --format '{{.State.Status}} {{.State.Health.Status}}') == 'running healthy' ]] || return 1
    docker exec "$id" python -c '
import urllib.request
from prometheus_client.parser import text_string_to_metric_families
with urllib.request.urlopen("http://127.0.0.1:3000/metrics",timeout=5) as r:
    families=list(text_string_to_metric_families(r.read(4*1024*1024).decode()))
samples={s.labels.get("result"):s.value for f in families for s in f.samples if s.name=="bank_login_attempts_total"}
assert all(k in samples and samples[k]>=0 for k in ("success","failure"))
print("PASS: active auth replica exports both login counters")' || return 1
  done
}
auth_metrics_deploy(){
  [[ "$1" == --confirm ]] || die 'use --confirm; recriacao controlada somente auth-service'
  local -a ids
  mapfile -t ids < <(main_dc ps --all -q auth-service)
  local n="${#ids[@]}" id old tag expected candidate rollback configtag digest
  (( n >= 2 && n <= 4 )) || die 'esperadas 2 a 4 replicas existentes'
  old=$(docker inspect "${ids[0]}" --format '{{.Image}}')
  tag=$(docker inspect "${ids[0]}" --format '{{.Config.Image}}')
  [[ "$old" =~ ^sha256:[0-9a-f]{64}$ && "$tag" =~ ^[a-z0-9][a-z0-9_.:/-]+$ && "$tag" != sha256:* ]] || die 'referencia de imagem nao suportada'
  for id in "${ids[@]}"; do
    [[ $(docker inspect "$id" --format '{{.Image}} {{.Config.Image}} {{.State.Status}} {{.State.Health.Status}}') == "$old $tag running healthy" ]] || die 'replicas divergentes ou nao saudaveis'
  done
  expected=$(main_dc config --format json | py -c 'import sys,json; c=json.load(sys.stdin); print(c["services"]["auth-service"].get("image") or c["name"]+"-auth-service")')
  [[ "$tag" == "$expected" || "$tag" == "$expected:latest" || "$tag:latest" == "$expected" ]] || die 'tag ativa diverge da configuracao'
  [[ $(docker image inspect "$tag" --format '{{.Id}}') == "$old" ]] || die 'tag local diverge do runtime; nao sobrescrever'
  digest=$(sha256sum "$ROOT/apps/backend/auth-service/auth_service/metrics.py"); digest="${digest%% *}"
  if docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --entrypoint python "$old" -c 'import hashlib,sys;assert hashlib.sha256(open("/app/auth_service/metrics.py","rb").read()).hexdigest()==sys.argv[1]' "$digest" >/dev/null 2>&1; then
    auth_metrics_runtime_check || die 'imagem ja corrigida, mas metricas ativas nao confirmadas'
    note 'PASS: imagem ativa ja corresponde ao fonte; nenhuma replica recriada'
    return
  fi
  rollback="cjbank-auth-metrics-rollback:${old:7:16}"
  candidate="cjbank-auth-metrics-candidate:${digest:0:16}-${old:7:12}"
  if docker image inspect "$rollback" >/dev/null 2>&1; then
    [[ $(docker image inspect "$rollback" --format '{{.Id}}') == "$old" ]] || die 'tag rollback divergente'
  else docker tag "$old" "$rollback"; fi
  docker build --network none --pull=false --build-arg "BASE_IMAGE=$rollback" -f "$ROOT/scripts/consolidation/auth-metrics.Dockerfile" -t "$candidate" "$ROOT/apps/backend/auth-service"
  docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --memory 128m --entrypoint python "$candidate" -c '
import hashlib,sys
from prometheus_client import CollectorRegistry
from auth_service.metrics import PrometheusAuthMetrics
assert hashlib.sha256(open("/app/auth_service/metrics.py","rb").read()).hexdigest()==sys.argv[1]
r=CollectorRegistry(); m=PrometheusAuthMetrics(r)
v=lambda label:r.get_sample_value("bank_login_attempts_total",{"result":label})
assert v("success")==v("failure")==0
m.login_attempt("failure")
assert v("failure")==1 and v("success")==0
print("PASS: candidate image code hash and login counter test")' "$digest"
  docker tag "$candidate" "$tag"
  note 'MAINTENANCE: recriacao somente auth-service; pode haver indisponibilidade breve'
  if main_dc up -d --no-deps --no-build --pull never --force-recreate --scale "auth-service=$n" --wait --wait-timeout 120 auth-service && auth_metrics_runtime_check; then
    note "PASS: auth atualizado; rollback preservado em $rollback"
  else
    note 'REVIEW: atualizacao falhou; restaurando imagem anterior'
    docker tag "$rollback" "$tag"
    main_dc up -d --no-deps --no-build --pull never --force-recreate --scale "auth-service=$n" --wait --wait-timeout 120 auth-service || note 'CRITICAL: rollback nao confirmado'
    return 1
  fi
}
