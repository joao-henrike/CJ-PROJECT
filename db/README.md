# Dados do CJ-PROJECT — bancos, inicialização e recuperação

> O CJ-PROJECT possui **dois bancos independentes**. A infraestrutura de referência é [Docker Compose](../infra/README.md); os scripts de criação aqui são para **ambiente fictício de laboratório**.

## 1. Quem armazena o quê

| Componente | Imagem declarada | Volume | Consumo | Guia |
| --- | --- | --- | --- | --- |
| `db` (MariaDB transacional) | `mariadb:11.4` | `mariadb_data` | `auth-service`, `accounts-api` e Zabbix Agent 2 | [MariaDB](mariadb/README.md) |
| `zabbix-db` (PostgreSQL) | `postgres:16-alpine` | `zabbix_db_data` | Configurações e histórico Zabbix, **não** o ledger | [Zabbix](../monitoring/zabbix/README.md) |

O `payments-service` não escreve em banco próprio: chama `accounts-api`, que mantém o ledger MariaDB. Não há replicação/HA automática do MariaDB. Ambas as imagens têm tags sem digest imutável, portanto patches efetivos dependem da imagem baixada.

## 2. Todos os arquivos deste diretório

| Caminho | Papel e execução |
| --- | --- |
| [`healthcheck.sh`](healthcheck.sh) | Executado pelo healthcheck do container MariaDB; valida SQL com `bank_app` |
| [`mariadb/001_schema.sql`](mariadb/001_schema.sql) | Cria tabelas, constraints, índice e seed de dados fictícios |
| [`mariadb/002_app_role.sh`](mariadb/002_app_role.sh) | Cria `bank_app` e autoriza SELECT/INSERT/UPDATE/DELETE |
| [`mariadb/003_zabbix_monitor.sh`](mariadb/003_zabbix_monitor.sh) | Cria `zbx_monitor` para monitoramento |
| [`mariadb/004_staff_admin.sql`](mariadb/004_staff_admin.sql) | Tabelas de papéis administrativos, casos, step-up e trilha de auditoria |

Os arquivos de `mariadb/` são montados em `/docker-entrypoint-initdb.d:ro` e processados somente **quando o volume de dados é inicializado pela primeira vez**; alterações SQL futuras exigem migração revisada com backup.

## 3. Verificação operacional sem revelar senhas

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps db zabbix-db
dc logs --tail=80 db zabbix-db
dc exec -T db sh -ec \
  'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot -N -e "SELECT 1"'
```

**Não** executar migrations ou restaurar dump antes de identificar projeto Compose, volumes, backups e impacto no schema. A troca de `infra/.env` não altera senhas já persistidas. Não usar `down -v`, `docker volume rm` nem SQL destrutivo como recuperação automática.

## 4. Recuperação e auditoria

- [Inventário completo de tabelas/colunas e contratos](../docs/API_FLUXOS_DADOS_MAIN.md)
- [Runbook de backup/restauração em ambiente isolado](../docs/runbooks/BACKUP_RESTAURACAO.md)
- [Playbook de MariaDB indisponível](../docs/playbooks/MARIADB_INDISPONIVEL.md)
- [Playbook de recuperação de dados](../docs/playbooks/RECUPERACAO_DADOS.md)

**Critério de pronto:** banco healthy, consulta autenticada `SELECT 1`, tabelas esperadas, aplicações capazes de ler dados fictícios e rotina de backup/restauração testada em cópia isolada. `SELECT 1` sozinho não prova integridade do ledger.
