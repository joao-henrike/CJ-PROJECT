# Runbook — acesso, segredos, MFA, roles e rotação

**Objetivo:** manter `infra/.env`, contas administrativas e segredos do CJ-PROJECT sem expor valores. **Ambiente:** laboratório fictício, nunca contas reais.

## Princípios

- Copie o **modelo inteiro** `infra/.env.example` para `infra/.env` em instalação nova; gere segredos diferentes e preserve `chmod 600`. O instalador HTTPS **não cria** o arquivo.
- Um `git pull` não deve substituir `.env`; diretórios `.local-ca/` contêm chaves privadas.
- `MARIADB_ROOT_PASSWORD`, `DB_APP_PASSWORD`, `JWT_SECRET`, `GRAFANA_ADMIN_PASSWORD`, `ZABBIX_DB_PASSWORD`, `ZABBIX_ADMIN_PASSWORD`, `ZABBIX_GRAFANA_PASSWORD`, `ZABBIX_MARIADB_MONITOR_PASSWORD` e `MFA_ENCRYPTION_KEY` são segredos diferentes.
- `GOOGLE_CLIENT_ID/SECRET/CALLBACK` e provedor SMS são opcionais; a `main` não encaminha explicitamente `SMS_PROVIDER_*` e `MFA_ENCRYPTION_KEY` a `accounts-api` no Compose base.
- Um segredo mudado **no arquivo** não atualiza automaticamente usuários MariaDB/Zabbix persistidos. `JWT_SECRET` alterado invalida sessões e pode interferir na derivação da chave MFA; planeje migração.

## Auditoria de permissões sem revelar valores

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
stat -c '%a %U:%G %n' infra/.env
git check-ignore -q infra/.env && echo 'PASS: .env ignorado'
git ls-files --error-unmatch infra/.env >/dev/null 2>&1 \
  && echo 'FALHA: .env versionado!' || echo 'PASS: .env não versionado'
```

Caso a permissão não seja 600, use `chmod 600 infra/.env`. Não faça `cat infra/.env` em sessão gravada/compartilhada.

## Acesso gerencial RBAC

A área administrativa reside no accounts-api e utiliza `staff_roles`, `admin_stepups`, `admin_cases`, `admin_audit_events`. Scripts de operação privilegiada:
- `sh scripts/admin-grant-role.sh USUARIO manager|supervisor` **altera staff_roles**: exige autorização e revisão.
- `sh scripts/admin-revoke-role.sh USUARIO` **desativa staff_roles** e remove `admin_stepups`; exige aprovação e confirmação do usuário correto.
- Ambos usam `docker compose -f infra/docker-compose.yml exec -T db` e SQL com root do banco. Não usar em resposta automática a alertas sem triagem e aprovação.

Antes de executar grants/revokes: registrar ticket, aprovações, usuário fictício, papel alvo, backup/impacto, confirmação pós-alteração e trilha de auditoria. Nunca inserir identidade desconhecida.

## Rotação controlada

1. Identificar escopo (JWT, DB, Zabbix, Grafana, Google, MFA, token MITRE) e donos.
2. Preservar backups e configuração anterior de forma segura, sem imprimir valores.
3. Alterar credencial **na origem persistida**, atualizar containers que a consomem e confirmar clientes e sessões/recuperação de MFA.
4. Registrar interrupções e validar tudo; descartar segredos antigos apenas após comprovação. Não gerar senhas novas para "tentar consertar" falha de conexão.

Ver [playbook de autenticação](../playbooks/AUTENTICACAO_FALHANDO.md), [incidente de segurança](../playbooks/INCIDENTE_SEGURANCA.md), [segurança do projeto](../../security/README.md).
