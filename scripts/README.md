# Scripts — catálogo operacional e de validação da main

> **Referência da execução:** raiz do clone Git; não pressupor que a pasta sempre se chame `CJ-PROJECT`. Veja [Runbooks](../docs/runbooks/README.md) e [Playbooks](../docs/playbooks/README.md) para pré-condições, critérios de aceite e resposta a falhas.

## Migração do cadastro por e-mail

[`migrate-email-signup.sh`](migrate-email-signup.sh) executa somente um `CREATE TABLE IF NOT EXISTS` definido por [`db/mariadb/005_email_signup.sql`](../db/mariadb/005_email_signup.sql). O [`up-https.sh`](up-https.sh) chama a migração automaticamente após subir a stack, incluindo em volumes já existentes. **Não** apaga usuários, contas, transações ou segredos. Para verificar a implantação, siga o [guia SMTP](../docs/EMAIL_VERIFICATION_SMTP.md).

## Inicialização, TLS e certificados

| Script | Função | Cuidados |
| --- | --- | --- |
| [`up-cjbank-local.sh`](up-cjbank-local.sh) | Configura `cjbank.com → 127.0.0.1`, CA privada, HTTPS e stack Compose | Executar como usuário normal; **exige** `infra/.env` preexistente |
| [`up-https.sh`](up-https.sh) | Sobe Compose base + overlay HTTPS + segurança | Não repara a preparação inicial incompleta automaticamente |
| [`dev-ca.sh`](dev-ca.sh) | Emite CA e certificado HTTPS com SAN de laboratório | Proteger `infra/.local-ca/ca.key` e `server.key` |
| [`trust-dev-ca.sh`](trust-dev-ca.sh) | Confia CA pública local no SO/NSS/Firefox | Reiniciar navegador; não utilizar CA para sites terceiros |

O [guia de instalação do zero](../docs/INSTALL_HTTPS_NEW_PC.md) explica copiar **todo** `infra/.env.example` e gerar os segredos antes de chamar o instalador.

## Testes e verificações

| Script | O que verifica | Impacto |
| --- | --- | --- |
| [`test-cjbank-local.sh`](test-cjbank-local.sh) | DNS local, TLS, HTTP e endpoints de health | Leituras HTTP |
| [`test-https.sh`](test-https.sh) | TLS no modo legado/local `localhost:8443` | Leituras HTTPS |
| [`test-firewall.sh`](test-firewall.sh) | Métodos, rate-limit, cabeçalhos e bloqueios da borda | Pode emitir tráfego de teste |
| [`test-network.sh`](test-network.sh) | DNS, isolamento, portas e rede Docker | Pode criar probes temporários |
| [`test-frontend-integration.cjs`](test-frontend-integration.cjs) | Contratos do frontend e rotas | Teste local Node |
| [`test-frontend-motion.cjs`](test-frontend-motion.cjs) | Animações e redução de movimento | Teste local Node |
| [`test-admin-console.cjs`](test-admin-console.cjs) | Controles do console gerencial | Teste local Node |
| [`validate-cjbank-total.sh`](validate-cjbank-total.sh) | Validador geral PASS/FAIL/WARN/SKIP | Modo `CJ_DEEP=1` amplia testes/builds |
| [`validate-extreme.sh`](validate-extreme.sh) | Auditoria ampla de configuração, serviços, testes e segurança | Confirmar o escopo antes de rodar |
| [`validate-e2e.sh`](validate-e2e.sh) | E2E de cadastro/login, pagamento recusado, Pix e cleanup SQL do usuário temporário | **Por padrão usa a stack principal, não o Compose isolado; só rodar em clone/Compose completo segregado** |
| [`smoke-test.sh`](smoke-test.sh) | Transferência a partir do cliente seed, pagamento e novas tabelas/registros | **Altera saldo seed e não implementa cleanup; somente stack descartável isolada** |
| [`validate-grafana-provisioning.py`](validate-grafana-provisioning.py) | Valida datasources, provider e JSON de dashboards | Estático |
| [`check-grafana-dashboards.py`](check-grafana-dashboards.py) | Verifica dashboards pela API Grafana | Precisa de Grafana ativo/credenciais configuradas |

## Migrações e operações privilegiadas

| Script | Efeito | Aprovação recomendada |
| --- | --- | --- |
| [`migrate-db.sh`](migrate-db.sh) | Reaplica esquema MariaDB e usuários de execução/monitoramento | Backup + revisão do schema; init não equivale a migration completa |
| [`migrate-admin.sh`](migrate-admin.sh) | Garante tabelas gerenciais | Backup; verificar permissões |
| [`admin-grant-role.sh`](admin-grant-role.sh) | Concede `manager` ou `supervisor` ao usuário especificado | **Escreve em `staff_roles`** |
| [`admin-revoke-role.sh`](admin-revoke-role.sh) | Desabilita papel gerencial e invalida step-up | **Escreve em `staff_roles` e `admin_stepups`** |

## Pré-checagem comum sem exibir segredos

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
git branch --show-current
git status -sb
test -s infra/.env && echo "PASS: infra/.env existe"
docker compose version
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml config --quiet
```

**Não** publicar `infra/.env`, `docker compose config` expandido, tokens JWT, mensagens contendo credenciais, dumps SQL ou chaves CA. Evitar `git reset --hard`, `docker compose down -v` e `docker system prune --volumes`. Consulte [CI e procedimentos](../docs/CI_TESTES_OPERACAO_MAIN.md) e [matriz de validação](../docs/VALIDATION_MATRIX.md).
