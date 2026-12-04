# R09–R12. Read-only preflight on the source; candidate docs go in private state.
docs_inventory_plan(){
  local d
  d=$(mktemp -d "$STATE/docs-inventory-XXXXXXXX")
  git ls-files -z | docker run --rm -i --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -e PYTHONDONTWRITEBYTECODE=1 --mount "type=bind,source=$ROOT/scripts/generate-doc-inventory.py,target=/generator.py,readonly" --mount "type=bind,source=$ROOT/README.md,target=/source-readme.md,readonly" --mount "type=bind,source=$d,target=/output" --entrypoint python "$PY" -c '
import runpy,sys
from pathlib import Path
m=runpy.run_path("/generator.py")
files=[x.decode("utf-8") for x in sys.stdin.buffer.read().split(b"\0") if x]
assert files and len(files)==len(set(files))
assert not any(x.lower() in {".github/readme",".github/readme.md",".github/readme.rst",".github/readme.txt",".github/readme.adoc"} for x in files)
block,inventory=m["render"](files)
readme=Path("/source-readme.md").read_text()
begin,end=m["BEGIN"],m["END"]
assert readme.count(begin)==readme.count(end)==1
a,b=readme.index(begin),readme.index(end)+len(end)
assert a<b
Path("/output/README.md").write_text(readme[:a]+block+readme[b:])
Path("/output/inventario-de-arquivos.md").write_text(inventory)
print("PASS: candidate inventory generated for",len(files),"tracked paths")
'
  local stale=0
  cmp -s "$ROOT/README.md" "$d/README.md" || stale=1
  cmp -s "$ROOT/docs/referencia/inventario-de-arquivos.md" "$d/inventario-de-arquivos.md" || stale=1
  note "DOCS_CANDIDATE=$d"
  if (( stale )); then
    note 'REVIEW: inventario rastreado desatualizado; candidatos gerados, nenhum documento substituido'
    return 2
  fi
  note 'PASS: README e inventario atualizados'
}
release_plan(){
  local d head remote count dirty other
  d=$(mktemp -d "$STATE/release-plan-XXXXXXXX")
  head=$(git rev-parse HEAD)
  remote=$(git rev-parse --verify --quiet 'refs/remotes/origin/engineering/consolidacao-portabilidade^{commit}' || true)
  git status --porcelain=v1 -z --untracked-files=all > "$d/worktree-status.bin"
  git diff --name-only -z > "$d/unstaged-paths.bin"
  git diff --cached --name-only -z > "$d/staged-paths.bin"
  dirty=$(git status --porcelain=v1 -uno | wc -l)
  other=$(git ls-files --others --exclude-standard | wc -l)
  printf 'head=%s\nremote=%s\ntracked_status_lines=%s\nuntracked=%s\n' "$head" "$remote" "$dirty" "$other" > "$d/context.txt"
  note "RELEASE_REPORT=$d"
  note "HEAD=$head tracked_status_lines=$dirty untracked=$other"
  local pending=0
  if [[ -n "$remote" ]]; then
    git log --format='%H' "$remote..$head" > "$d/local-only-commits.txt"
    git diff --name-only -z "$remote" "$head" > "$d/branch-difference-paths.bin"
    count=$(wc -l < "$d/local-only-commits.txt")
    note "DETAIL: commits locais ausentes da referencia publicada=$count"
    if ! git merge-base --is-ancestor "$head" "$remote"; then
      pending=1
      note 'REVIEW: HEAD local ainda nao esta contido na referencia publicada'
    fi
  else
    pending=1
    note 'REVIEW: referencia publicada ausente; fetch com refspec explicito'
  fi
  git ls-files -z | py -c '
import sys,re
from pathlib import PurePosixPath
paths=[PurePosixPath(x.decode()) for x in sys.stdin.buffer.read().split(b"\0") if x]
bad=[]
for p in paths:
    if p.parts[:2]==("infra",".local-ca") or p.name==".env" or p.name in {"bundle.cjenc","recovery.cjcap","mariadb.sql","zabbix.dump"} or any(x in {"node_modules",".autoscaler-metrics"} for x in p.parts) or p.suffix in {".apk",".aab",".jks",".keystore"}:
        bad.append(p)
if bad:
    print("FAIL: prohibited private/generated tracked path count",len(bad))
    raise SystemExit(1)
print("PASS: no prohibited backup, private configuration or generated build path in tracked inventory")
'
  if (( dirty || other )); then
    pending=1
    note 'REVIEW: reconciliar alteracoes locais individualmente; nenhum git add, commit ou push automatico'
  fi
  note 'LIMIT: path scan is not a content/history secret scanner, CI result or permission to publish'
  if (( pending )); then return 2; fi
}
consolidation_ci(){
  local f
  cached "$PY"
  bash -n "$ROOT/scripts/cjbank.sh"
  for f in "$ROOT"/scripts/consolidation/*.sh; do bash -n "$f"; done
  docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --mount "type=bind,source=$ROOT/scripts/consolidation,target=/checks,readonly" --entrypoint python "$PY" -c '
import ast,pathlib
paths=sorted(pathlib.Path("/checks").glob("*.py"))
assert paths
for p in paths: ast.parse(p.read_text(),filename=p.name)
print("PASS:",len(paths),"consolidation Python sources parsed without executing")
'
  static_tests
  note 'PASS: local containerized static suite; backend integration and hosted CI remain separate'
}
