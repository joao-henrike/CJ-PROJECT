# Runbook — Zabbix Server, Agent 2, PostgreSQL e bootstrap

**Versões:** Zabbix `7.4.16` para server/web/agent2; PostgreSQL `16-alpine`. **Escopo:** monitoramento MariaDB transacional por Agent 2 e visualização Grafana. O estado do Zabbix não se confunde com a base do aplicativo.

## 1. Dependências

- `zabbix-db`: PostgreSQL independente com `zabbix_db_data`, rede `zabbix_net`.
- `zabbix-server`: pollers/cache e lógica Zabbix; espera banco PostgreSQL healthy.
- `zabbix-web`: `127.0.0.1:8082`, API JSON-RPC; espera banco e server.
- `zabbix-agent2`: alcança MariaDB na `data_net` e server na `zabbix_net`.
- `zabbix-bootstrap`: job Python 3.12 Alpine, executa `monitoring/zabbix/bootstrap.py`, importa template MySQL Agent 2, cria host `bank-db-mariadb` e login `grafana_reader`.
- Grafana depende de `zabbix-bootstrap` `service_completed_successfully`, então uma falha do bootstrap pode bloquear o Grafana.

## 2. Conferência inicial

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps db zabbix-db zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap grafana
dc logs --tail=120 zabbix-bootstrap zabbix-server zabbix-web zabbix-agent2
```

Esperado: PostgreSQL e Zabbix Web healthy, Agent 2/Server rodando, job bootstrap **Exited(0)**. É normal o job terminar; não deve ficar Running permanentemente.

## 3. Procedimento de diagnóstico

Se `bootstrap` falhar, salve logs **antes** de reiniciar. Em 16/11/2026 foi corrigida na `main` a atualização de hosts já existentes: `host.update` **não** recebe `interfaces`, pois interfaces com itens vinculados não podem ser alteradas dessa forma. `host.create` mantém a configuração inicial da interface. Há três testes isolados em `monitoring/zabbix/tests/test_bootstrap.py`, executados na CI. Isso é uma correção de causa provável; **o erro concreto no Kali depende dos logs**.

Verificar na UI Zabbix `Monitoring → Hosts` e `Latest data`: host `bank-db-mariadb`, template MySQL by Zabbix agent 2, macros DSN `tcp://db:3306` e usuário `zbx_monitor`. Não exibir a macro de senha. Confira os itens com valores recentes, não apenas o host "Enabled".

## 4. Grafana

O datasource `Zabbix` usa `http://zabbix-web:8080/api_jsonrpc.php`, `grafana_reader` e a variável `ZABBIX_GRAFANA_PASSWORD`. A conexão com datasource saudável não garante coleta no MariaDB. Para incompatibilidade de plugin, compare versão `alexanderzobnin-zabbix-app@6.10.1` e logs do Grafana.

## 5. Cuidados e recuperação

Nunca remover `zabbix_db_data` nem `mariadb_data` para corrigir erro de bootstrap. Não reemitir `ZABBIX_*` depois do primeiro start: mudar o `.env` sem atualizar contas persistidas rompe autenticação. Para backup do histórico use [runbook de backup](BACKUP_RESTAURACAO.md). Para sintomas específicos use [playbook Zabbix](../playbooks/ZABBIX_BOOTSTRAP.md).
