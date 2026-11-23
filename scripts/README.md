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
| [`validate-cjbank-baseline.sh`](validate-cjbank-baseline.sh) | P0-01: auditoria da stack, SHA e relatório privado; `--start` inicia via instalador oficial | Sem flags somente leitura; não substitui teste GUI ou restore |
| [`validate-extreme.sh`](validate-extreme.sh) | Auditoria ampla de configuração, serviços, testes e segurança | Confirmar o escopo antes de rodar |
| [`validate-e2e.sh`](validate-e2e.sh) | E2E de cadastro/login, pagamento recusado, Pix e cleanup SQL do usuário temporário | **Por padrão usa a stack principal, não o Compose isolado; só rodar em clone/Compose completo segregado** |
| [`smoke-test.sh`](smoke-test.sh) | Transferência a partir do cliente seed, pagamento e novas tabelas/registros | **Altera saldo seed e não implementa cleanup; somente stack descartável isolada** |
| [`validate-grafana-provisioning.py`](validate-grafana-provisioning.py) | Valida datasources, provider e JSON de dashboards | Estático |
| [`check-grafana-dashboards.py`](check-grafana-dashboards.py) | Verifica dashboards pela API Grafana | Precisa de Grafana ativo/credenciais configuradas |


## P0-01 — baseline automatizada da stack local

A partir de um clone na `main`, com `infra/.env` configurado e Docker disponível:

```bash
# Opcional: atualize somente se seu working tree permitir um fast-forward seguro.
git pull --ff-only origin main

# Se os containers ja estiverem ativos: auditoria sem alterar dados/containers.
bash scripts/validate-cjbank-baseline.sh

# Se Docker foi limpo: sobe a stack HTTPS e depois executa a auditoria.
bash scripts/validate-cjbank-baseline.sh --start

# Opcional: inclui testes integrados de backend em Compose de teste isolado.
bash scripts/validate-cjbank-baseline.sh --deep
```

O script usa `validate-cjbank-total.sh`, que agora resolve o nome efetivo do projeto pela configuração Compose, a menos que `CJ_PROJECT` seja definido intencionalmente. Os resultados são guardados com permissões restritas fora do repositório, em `~/.local/state/cjbank-baseline/auditoria-*/` por padrão. Arquivos: `resultado.md`, `auditoria.log` e, se disponível, `resultados.tsv`. O `--start` também cria `inicializacao.log`. **Não versionar nem publicar logs locais sem revisar dados sensíveis.**

O `--start` pode ajustar `/etc/hosts`, confiança CA e URLs em `infra/.env`, construir imagens, iniciar containers e executar a migração aditiva de e-mail. **Não** executa prune, `down -v`, exclusão de volumes ou reset do banco. `PASS` com WARN/SKIP não é homologação de E2E de navegador, NFC ou restauração; esses itens são validações adicionais.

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
