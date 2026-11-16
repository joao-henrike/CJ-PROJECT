# Runbook — backup e restauração controlada dos dados

**Objetivo:** preservar dados da instância fictícia e testar a capacidade de restauração. **Aplicação:** `mariadb_data` (transações), `zabbix_db_data` (histórico Zabbix), `grafana_data` (painéis), `prometheus_data`, `loki_data`, `alloy_data`. **Não há RPO/RTO medido nesta versão**; não chamar backup de recuperação comprovada antes de testar restore.

## 1. Preparação e autorização

Registre commit, data, projeto Compose e responsável. Confirme espaço em disco, segredos existentes e estado do banco. A execução cria dumps com dados fictícios que ainda devem ser tratados como confidenciais. Não versionar dumps, chaves TLS ou `infra/.env`.

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
umask 077
mkdir -p backups
chmod 700 backups
dc ps db zabbix-db
```

## 2. Backup lógico do MariaDB (sem senha em argumentos de CLI)

```bash
name="backups/cjbank-mariadb-$(date +%Y%m%d-%H%M%S).sql"
dc exec -T db sh -ec \
  'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb-dump --protocol=socket -uroot --single-transaction "$MARIADB_DATABASE"' > "$name" || exit 1
chmod 600 "$name"
test -s "$name" && echo "Dump MariaDB gravado (não exibir conteúdo)."
```

`--single-transaction` é apropriado para tabelas transacionais InnoDB, mas não substitui validação do dump e dos engines. Não exporte dados de produção.

## 3. Backup lógico separado do PostgreSQL Zabbix

```bash
name="backups/cjbank-zabbix-$(date +%Y%m%d-%H%M%S).sql"
dc exec -T zabbix-db sh -ec \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$name" || exit 1
chmod 600 "$name"
test -s "$name" && echo "Dump PostgreSQL Zabbix gravado."
```

Esses dois dumps **não** incluem arquivos de CA, configurações de `infra/.env`, dashboards persistidos, logs Loki nem séries do Prometheus; mantenha procedimento separado de backup dos volumes/configs se forem essenciais. Não copie chave privada em ticket ou repositório.

## 4. Inventário e integridade

```bash
find backups -maxdepth 1 -type f -name 'cjbank-*.sql' \
  -printf '%f %s bytes\n'
sha256sum backups/cjbank-*.sql
```

Guarde os hashes em inventário restrito, verifique permissões e retenção. Uma soma SHA íntegra não comprova que o SQL importa sem erros.

## 5. Restauração — somente em ambiente de teste isolado

1. Prepare **outro projeto Compose**, outro conjunto de volumes e portas, e segredos compatíveis; confirme que não aponta para o banco original.
2. Rode importação dos dumps **nesse destino isolado** após validar versão/schema e nomes de banco. Não inclua comando de importação contra a stack ativa em um script de rotina.
3. Compare contagem de tabelas, integridade referencial, contas fictícias de prova, healths e testes E2E. Teste restauração também do PostgreSQL se histórico Zabbix for objetivo.
4. Documente tempo real de backup e restore, RPO/RTO medidos, checksum, resultado e rollback. Se falhar, preserve dump e logs para análise.

**Ponto de atenção:** scripts `docker-entrypoint-initdb.d` só são executados automaticamente em volume vazio. Depois de schema novo, a importação/restauração deve ser compatível com as versões do aplicativo; `CREATE TABLE IF NOT EXISTS` não faz migração de colunas.

## 6. Situações de emergência

Em incidente de corrupção de banco, primeiro preservar logs, status e estado, sem executar `down -v`, `docker volume rm`, redefinir senha ou aplicar dump por cima da base. Consulte [playbook MariaDB](../playbooks/MARIADB_INDISPONIVEL.md), [playbook de recuperação](../playbooks/RECUPERACAO_DADOS.md) e [README do banco](../../db/mariadb/README.md).
