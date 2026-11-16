# Runbook — operação diária do CJ-PROJECT

**Escopo:** ambiente Linux local Docker Compose, branch `main`, modo HTTPS com overlays de segurança. **Perfil:** operador de laboratório. **Dependências:** Docker/Compose 2.24+, `infra/.env` previamente gerado, CA local. **Regra:** verificações sem escrita em transações de clientes reais.

## Entrada, pré-checagem e registro

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || { echo "ERRO: configure infra/.env"; exit 1; }
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
git branch --show-current
git status -sb
git rev-parse --short HEAD
docker compose version
dc config --quiet
```

Registre **commit**, data/hora, projeto Compose, hostname/ambiente e resultado; não inclua o conteúdo do `.env` nem `docker inspect` com variáveis sensíveis.

## Início e estado

```bash
bash scripts/up-cjbank-local.sh   # se a stack estiver desligada
dc ps
```

Confirme que `db`, `auth-service`, `accounts-api`, `payments-service`, `frontend`, `gateway`, `firewall` e `tls-edge` estão em execução e os serviços com healthchecks estão `healthy`. `zabbix-bootstrap` é um job: `Exited (0)` representa sucesso, não falha.

## Validação da entrada web e APIs

```bash
getent ahostsv4 cjbank.com | head -1
curl --noproxy '*' -fsS -o /dev/null -w 'Landing HTTP %{http_code}\n' https://cjbank.com/
for path in /login.html /api/auth/health /api/accounts/health /api/payments/health /tls-health; do
  curl --noproxy '*' -fsS -o /dev/null -w "$path HTTP %{http_code}\n" "https://cjbank.com$path"
done
bash scripts/test-cjbank-local.sh
```

**Critério de aceite:** DNS local 127.0.0.1, CA/hostname válidos, respostas 200; para login e transações é necessária **validação funcional adicional** com conta fictícia. `/tls-health` sozinho não comprova serviço.

## Observabilidade

```bash
curl --noproxy '*' -fsS http://127.0.0.1:9090/-/ready
curl --noproxy '*' -fsS http://127.0.0.1:3100/ready
curl --noproxy '*' -fsS http://127.0.0.1:3001/api/health
dc ps prometheus grafana loki alloy zabbix-web
```

Confirme em Prometheus `/targets`, Grafana datasources, Loki últimas entradas e Zabbix Latest data. **Running** não prova dados recentes.

## Inspeção de logs (somente janela relevante)

```bash
dc logs --tail=80 tls-edge firewall gateway frontend
dc logs --tail=80 auth-service accounts-api payments-service db
dc logs --tail=80 prometheus grafana loki alloy zabbix-server zabbix-bootstrap
```

Se ocorrer falha, não tente corrigir todos os serviços ao mesmo tempo. Acione [playbooks](../playbooks/README.md), preserve evidências antes de reiniciar, documente resultado de cada ação. **Proibido `docker compose down -v`, `prune --volumes` e reset de senha por tentativa.**

## Encerramento do turno

Registrar componentes OK/DEGRADED/FAIL, alertas sem dados, histórico de mudanças, pendências e próximo responsável. Anotar somente informações não sensíveis. Links: [topologia](../../infra/README.md), [monitoramento](OBSERVABILIDADE.md), [incident response](../playbooks/INCIDENTE_SEGURANCA.md).
