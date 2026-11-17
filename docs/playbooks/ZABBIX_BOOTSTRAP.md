# Playbook — Zabbix bootstrap não conclui e Grafana fica bloqueado

> **Gatilho:** observar o sintoma descrito no título. **Impacto potencial:** Monitoramento especializado MariaDB e dashboards dependentes degradados; aplicação bancária pode continuar funcionando. Não alterar produção ou dados de terceiros; este é um laboratório em Docker Compose.

## 1. Triagem factual e acionamento

Registrar horário, SHA `main`, projeto Compose, serviços atingidos e erro exato, sem expor credenciais. Separar fatos do que ainda é hipótese.

## 2. Hipóteses a testar

- `zabbix-db` ou `zabbix-web` ainda não healthy
- Credenciais ZABBIX persistidas diferentes do `.env`
- Zabbix API `host.update` rejeita `interfaces` vinculadas a itens
- Template ou host já existente com estado inesperado
- Grafana depende do job `service_completed_successfully`

## 3. Coleta de evidências (somente leitura)

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps zabbix-db zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap grafana
dc logs --tail=150 zabbix-bootstrap zabbix-web zabbix-server
dc logs --tail=70 zabbix-agent2
curl --noproxy '*' -sS -o /dev/null -w '%{http_code}\n' \
 http://127.0.0.1:8082/
```

Antes de ações corretivas, preservar logs e registrar se o problema continua reproduzível. Não compartilhar dumps brutos de credenciais, sessões ou transações.

## 4. Contenção proporcional

Não apagar `zabbix_db_data` ou `mariadb_data`, não recriar Admin/Grafana reader sem planejar rotação e não remover host monitorado. Salvar trace do `host.update` antes de alterar interface.

## 5. Recuperação controlada

Validar o traceback dos logs do job. A `main` já foi corrigida para preservar interfaces de hosts existentes: `host.update` não transmite `interfaces`, enquanto `host.create` ainda cria a interface. Depois de `git pull --ff-only origin main`, executar `python3 -m unittest discover -s monitoring/zabbix/tests -v`, validar Compose e iniciar apenas `zabbix-bootstrap` com `docker compose ... up -d --no-deps --force-recreate zabbix-bootstrap` **somente se** `zabbix-web` e dependências estiverem ativas; consultar novamente logs e `ps -a`. Não editar host nem apagar volumes.

## 6. Critérios de retorno

Bootstrap exit 0, host `bank-db-mariadb` com template MySQL Agent 2 e dados recentes, Grafana inicia e datasource `zabbix` responde.

## 7. Comunicação e encerramento

Informar impacto, hipótese confirmada/descartada, ação aplicada, resultado de testes, tempo de indisponibilidade e pendências; atualizar runbook e registrar regressão. Em suspeita de comprometimento, seguir [INCIDENTE_SEGURANCA.md](INCIDENTE_SEGURANCA.md) antes de apagar ou sobrescrever evidências.

**Referências:** [Zabbix](../../monitoring/zabbix/README.md), [runbook Zabbix](../runbooks/ZABBIX_PROVISIONAMENTO.md), [Grafana](../../monitoring/grafana/README.md).