# MariaDB — banco transacional do CJ-PROJECT

> **Versão declarada:** `mariadb:11.4`. Fonte: [Compose](../../infra/docker-compose.yml), [schema](001_schema.sql), [papel de aplicação](002_app_role.sh), [papel Zabbix](003_zabbix_monitor.sh), [admin](004_staff_admin.sql), [healthcheck](../healthcheck.sh).

## Arquitetura de dados

O banco transacional `db` atende **auth-service** e **accounts-api**; payments-service delega operações a accounts-api. Não é o PostgreSQL `zabbix-db`, que armazena apenas dados do monitoramento.

| Configuração | Valor |
| --- | --- |
| Imagem | `mariadb:11.4`, patch mutável da tag |
| Banco | `MARIADB_DATABASE` (default `banco_aurora`) |
| Porta interna | `db:3306` em `data_net` (internal) |
| Porta host | `127.0.0.1:3307:3306` (diagnóstico local) |
| Volume | `mariadb_data:/var/lib/mysql` |
| TZ padrão SQL | `--default-time-zone=+00:00` |
| Inicialização de dados | `../db/mariadb:/docker-entrypoint-initdb.d:ro` |
| Health | `db/healthcheck.sh` via `CMD sh` |
| Segredos | `MARIADB_ROOT_PASSWORD`, `DB_APP_PASSWORD`, `ZABBIX_MARIADB_MONITOR_PASSWORD` no `infra/.env` |
| Rede | `data_net`; apenas APIs e Zabbix Agent 2 recebem acesso |

## Schema e responsabilidades

| Arquivo | Função | Tabelas/usuário |
| --- | --- | --- |
| `001_schema.sql` | Estrutura e seeds fictícios do ledger | `customers`, `users`, `accounts`, `transactions`, `pix_keys`, `payment_cards`, `account_preferences`, `account_security_settings`, `auth_sessions`, `auth_access_events`, `phone_verification_challenges`, `scheduled_transfers` |
| `002_app_role.sh` | Criação/permissões para `bank_app` | SELECT/INSERT/UPDATE/DELETE no banco da aplicação |
| `003_zabbix_monitor.sh` | Credencial de leitura técnica `zbx_monitor` | Coleta de saúde/indicadores MariaDB via Zabbix Agent 2 |
| `004_staff_admin.sql` | Governança e auditoria | `staff_roles`, `admin_stepups`, `admin_cases`, `admin_audit_events` |

**Muito importante:** `docker-entrypoint-initdb.d` só é aplicado automaticamente quando o volume do MariaDB está **vazio**. Após atualizações da `main`, um arquivo SQL alterado **não migra** uma base persistente. Consulte o [catálogo de campos e constraints](../../docs/API_FLUXOS_DADOS_MAIN.md) e a rotina de migração antes de mudar tabelas.

## Operação e verificação sem divulgar senhas

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps db
dc logs --tail=100 db
# Query local dentro do banco; senha vem do ambiente do próprio container
dc exec -T db sh -ec \
  'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot -N -e "SELECT 1"'
```

Para **conferir existência de tabelas**, use `SHOW TABLES` com o mesmo padrão de conexão, sem exportar dados dos clientes. Para backup lógico autorizado, consulte [runbook backup/restore](../../docs/runbooks/BACKUP_RESTAURACAO.md). Nunca coloque senha em argumentos de CLI, capturas ou logs públicos.

## Falhas comuns e procedimentos

- Healthcheck falha: verifique `dc logs db`, volume e privilégios `bank_app`; não apague volumes nem redefina credenciais cegamente.
- `Access denied`: o `infra/.env` pode ter sido regenerado após criação do volume; alterações de env não mudam automaticamente usuários já persistidos. Reconcilie com processo de rotação autorizado.
- Esquema incompleto após `git pull`: confira migrations, versão do schema e backup. `CREATE TABLE IF NOT EXISTS` não atualiza colunas existentes.
- Sem espaço/dados corrompidos: preservar evidências e backup antes de reparo; não fazer `docker compose down -v` ou forçar inicialização em base quebrada.
- Volumes de `zabbix-db` e `mariadb_data` são diferentes; jamais restaurar dump MariaDB no PostgreSQL do Zabbix.

## Limites

Uma instância MariaDB; **sem replicação/failover automático**. A base é fictícia, as transações são simuladas e contas/seeds não devem conter dados reais. Retenção, RPO/RTO e restore precisam ser testados periodicamente; a existência de script de dump não é prova de restauração testada.

Veja [playbook de banco indisponível](../../docs/playbooks/MARIADB_INDISPONIVEL.md) e [runbook de backup](../../docs/runbooks/BACKUP_RESTAURACAO.md).
