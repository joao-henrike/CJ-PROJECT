# Playbook — MariaDB indisponível, conexões recusadas ou Access denied

> **Gatilho:** `db` unhealthy, APIs falham no startup/health, `Access denied` ou tabela ausente. **Severidade inicial sugerida:** Alta para auth/accounts/ledger. Ajuste conforme impacto real; não presumir causa só pelo sintoma. **Ambiente:** laboratório da `main` com HTTPS/Compose e operações fictícias.

## 1. Triagem e impacto

- Confirmar momento de início, SHA Git, serviços afetados, alcance (web, API, DB, monitoramento) e quem observou o problema.
- Separar **fatos**, **hipóteses** e **ação proposta**. Registrar resposta HTTP e erros concretos sem segredos.
- Não usar `docker compose down -v`, recriar banco ou regenerar senhas enquanto causa não estiver confirmada.

## 2. Hipóteses que precisam de teste

1. Volume sem espaço/erro de IO ou banco não inicializado
2. Credencial `bank_app` diferente da existente no volume por troca indevida do `.env`
3. Migração de schema não aplicada em volume antigo
4. Problema de DNS `db:3306` na `data_net`

## 3. Coleta de evidências — somente leitura

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps db auth-service accounts-api zabbix-agent2
dc logs --tail=120 db auth-service accounts-api
dc exec -T db sh -ec \
 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot -N -e "SELECT 1"'
dc exec -T db sh -ec \
 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot "$MARIADB_DATABASE" -N -e "SHOW TABLES"'
```

Guarde logs/observações com data, commit e contexto mínimo; o resultado do comando pode conter informação interna. **Não envie tokens, CPF, senha ou dump de transações.**

## 4. Contenção e decisões

- Preservar logs, status e backup antes de migração/restart. Não executar `down -v` nem remover `mariadb_data`.
- Confirmar se os segredos persistidos pertencem ao mesmo `COMPOSE_PROJECT_NAME`; não regenerar senhas.
- Se `SELECT 1` passa mas aplicação falha, investigar usuário `bank_app`, permissões e schema, não culpar o banco por padrão.
- Mudanças em SQL requerem backup e compatibilidade; scripts de init só são executados em volume vazio.

## 5. Recuperação proporcional à causa

Somente após evidência e autorização: corrigir configuração/credencial na origem apropriada, executar migração revisada com backup, reiniciar serviço alvo preservando o volume. Evitar restauração sobre instância ativa sem plano.

## 6. Validação de retorno

MariaDB health e `SELECT 1`, tabelas esperadas, auth/accounts healthy, consultas de leitura e fluxos autorizados fictícios, Zabbix coleta voltando.

## 7. Encerramento e pós-incidente

Registrar impacto observado, causa demonstrada versus hipótese não confirmada, comando de correção, versões, status de serviços, teste de regressão, falhas residuais, rollback disponível e melhoria preventiva. Se relacionado a acesso indevido ou dado sensível, abrir [playbook de incidente de segurança](INCIDENTE_SEGURANCA.md) e preservar evidências antes de mudanças.

**Referências:** [MariaDB](../../db/mariadb/README.md), [backup](../runbooks/BACKUP_RESTAURACAO.md), [recuperação de dados](RECUPERACAO_DADOS.md).