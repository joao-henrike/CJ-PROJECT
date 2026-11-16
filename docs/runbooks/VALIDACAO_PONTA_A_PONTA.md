# Runbook — validação ponta a ponta de envio, recebimento e observabilidade

> **Objetivo:** verificar de forma reproduzível o caminho **navegador HTTPS → TLS-edge → firewall → gateway → Auth/Accounts/Payments → MariaDB → métricas/logs/alertas/Grafana/Zabbix**, distinguindo prova de conectividade, processamento de operação fictícia, persistência e observabilidade. **Escopo:** somente laboratório CJ-PROJECT, branch `main`, com o Compose de HTTPS. **Nenhuma garantia de entrega perfeita ou banco real decorre apenas de healthchecks.**

## 1. Segurança e pré-condições

- Use **exclusivamente contas fictícias**. Testes de transferência e pagamento alteram saldos e transações no banco de demonstração.
- Em todas as etapas, registre data, commit SHA, projeto Docker e resultados, mas **não copie `infra/.env`**, JWT, senhas, OTP, CPF ou dumps pessoais para relatórios.
- Não regenere credenciais em volumes existentes; não execute `docker compose down -v`, `prune --volumes` ou comandos SQL destrutivos.
- Para testes que escrevem dados, use **o Compose isolado `infra/docker-compose.test.yml`** ou uma stack separada previamente autorizada; verifique os scripts e suas opções antes de iniciar.

## 2. Pré-checagem de código e Compose (somente leitura)

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || { echo "ERRO: falta infra/.env"; exit 1; }
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
git branch --show-current
git rev-parse HEAD
git status -sb
docker compose version
dc config --quiet || exit 1
dc ps
```

**Aceite:** `main`, configuração sem erro, serviços essenciais `running/healthy` e `zabbix-bootstrap` concluído com `exit 0`. A propriedade `healthy` de um serviço não garante que toda a API de negócios esteja funcionando.

## 3. Entrada HTTPS e encaminhamento das APIs (somente leitura)

```bash
getent ahostsv4 cjbank.com | head -1
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt \
  -verify_hostname cjbank.com infra/.local-ca/server.crt
for path in /tls-health / /login.html \
  /api/auth/health /api/accounts/health /api/payments/health; do
  curl --noproxy '*' --silent --show-error \
    -o /dev/null -w "$path HTTP %{http_code} / tempo %{time_total}s\n" \
    "https://cjbank.com$path"
done
bash scripts/test-cjbank-local.sh
```

**Aceite:** hostname do mesmo computador apontando a `127.0.0.1`; cadeia CA válida; todos os caminhos de saúde/página com HTTP 200, **sem** `curl -k`. Se `/tls-health` funciona mas `/` retorna 500, use [playbook frontend HTTP500](../playbooks/FRONTEND_HTTP500.md) e não altere o banco.

## 4. Consistência do MariaDB (leitura somente)

```bash
dc ps db auth-service accounts-api payments-service
dc exec -T db sh -ec \
  'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot -N -e "SELECT 1"'
dc exec -T db sh -ec \
  'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot "$MARIADB_DATABASE" -N -e "SHOW TABLES"'
```

**Aceite:** SQL conectado como usuário autorizado e 16 tabelas esperadas da soma de `001_schema.sql` e `004_staff_admin.sql` em instalação atualizada. **Atenção:** `SHOW TABLES` não comprova ausência de duplicatas, integridade do ledger ou idempotência. Scripts de init não atualizam volumes já existentes automaticamente.

## 5. Verificar métricas geradas e realmente recebidas

```bash
curl --noproxy '*' -fsS http://127.0.0.1:9090/-/ready
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/targets
curl --noproxy '*' -fsSG \
  --data-urlencode 'query=up' \
  http://127.0.0.1:9090/api/v1/query
curl --noproxy '*' -fsSG \
  --data-urlencode 'query=sum by (servico) (rate(bank_http_requests_total[5m]))' \
  http://127.0.0.1:9090/api/v1/query
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/rules
```

`up=1` indica que o **scrape target** foi alcançado no último scrape; compare com a lista de jobs e timestamps da API. Uma query de taxa sem dados no período pode ser vazia legitimamente. Prometheus consulta DNS de serviços, portanto o scrape não prova individualmente todas as réplicas. O gerador de tráfego sintético produz dados, inclusive falhas intencionais, e pode interferir na leitura de indicadores.

## 6. Logs Docker → Alloy → Loki → Grafana

```bash
dc ps alloy loki grafana
dc logs --tail=80 alloy loki
curl --noproxy '*' -fsS http://127.0.0.1:3100/ready
curl --noproxy '*' -fsSG \
  --data-urlencode 'query={compose_project=~".+"}' \
  --data-urlencode 'limit=15' \
  http://127.0.0.1:3100/loki/api/v1/query_range
```

**Aceite:** Alloy sem erro de leitura persistente, Loki respondendo `/ready`, eventos **recentes** com `compose_project`, e consulta equivalente no Grafana Explore. Não compartilhar payloads de logs; podem conter informações operacionais internas. Retenção Loki configurada `168h`.

## 7. Grafana, Zabbix e alertas

```bash
curl --noproxy '*' -fsS http://127.0.0.1:3001/api/health
curl --noproxy '*' -fsS http://127.0.0.1:9093/-/ready
curl --noproxy '*' -fsS http://127.0.0.1:9093/api/v2/alerts
dc ps zabbix-db zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap grafana
dc logs --tail=100 zabbix-bootstrap zabbix-agent2 grafana
python3 scripts/validate-grafana-provisioning.py
```

**Aceite funcional (não somente HTTP):** Zabbix com host `bank-db-mariadb` coletando valores atuais, datasource Zabbix funcionando; Grafana com datasources Prometheus/Loki/Zabbix e **27 painéis JSON declarados** corretamente importados/consultáveis. Há diferenças entre JSON legado e schema Grafana v2: a presença dos arquivos não prova importação. Alertmanager não tem e-mail/Discord configurado; o receptor MITRE é opcional.

## Atenção: os scripts E2E existentes NÃO são read-only nem isolados por padrão

A auditoria do código em `scripts/validate-e2e.sh` mostrou que ele usa explicitamente **`infra/docker-compose.yml` da instalação em execução**, com `BASE_URL` padrão **`http://127.0.0.1:8080`**. O script cria um usuário/conta, emite login, tenta um pagamento sem saldo, cria/remove chave Pix e executa **SQL de exclusão do usuário temporário ao final**. Isso é **escrita real no banco fictício**, apesar do esforço de limpeza. Ao usar apenas o modo HTTPS, a URL padrão 8080 pode nem estar publicada.

O arquivo `infra/docker-compose.test.yml` configura um ambiente **efêmero para pytest de backend**, não uma réplica completa do frontend/API web. Ele **não** torna `validate-e2e.sh` isolado automaticamente. Para rodar E2E HTTP com segurança, primeiro é necessário preparar **um projeto Compose completo e separado**, com nomes de volumes/portas próprios, credenciais exclusivas e revisão do comportamento SQL de cleanup.

Outro script, `scripts/smoke-test.sh`, é **mais invasivo**: cria um usuário novo, realiza transferência a partir do cliente seed `cliente1` e pagamento, e **não inclui cleanup/rollback** no fluxo; ele não deve ser usado no ambiente persistente que se quer preservar. As operações são fictícias, mas modificam os saldos no banco do laboratório.

**Os comandos das seções 2–7 deste runbook são de consulta**. As operações de negócio da seção 8 são somente um **plano de teste para uma stack segregada**, não instrução para executar os scripts contra o banco atual. Nunca apagar registros de transação em massa para reverter smoke tests.

## 8. Verificação de transferência real dentro do laboratório — somente stack isolada

Para provar **envio e recebimento** de uma operação fictícia, o teste precisa ir além de `HTTP 200`: registrar saldo de origem e destino **antes**, executar uma transferência identificada com **uma mesma `Idempotency-Key`**, consultar ambos os saldos e ledger **depois**, confirmar persistência em MariaDB e repetir a solicitação com a **mesma chave** para verificar que não debita duas vezes. Use a suíte existente e **não crie uma transação sem chave por tentativa**.

Arquivos relevantes: [`scripts/validate-e2e.sh`](../../scripts/validate-e2e.sh), [`scripts/smoke-test.sh`](../../scripts/smoke-test.sh), [`infra/docker-compose.test.yml`](../../infra/docker-compose.test.yml), [`accounts_api/services.py`](../../apps/backend/accounts-api/accounts_api/services.py) e [`accounts_api/repositories.py`](../../apps/backend/accounts-api/accounts_api/repositories.py).

**Pré-condição obrigatória:** revisar se os scripts E2E estão configurados para o Compose de teste isolado. Os scripts podem criar usuários, transações e dados temporários. `CJ_DEEP=1` adiciona testes isolados ao validador total, mas **não significa que todo cenário de negócio, concorrência ou recuperação foi coberto**.

Para conhecer os comandos de testes declarados sem executá-los:

```bash
sed -n '1,125p' scripts/validate-e2e.sh
sed -n '1,125p' scripts/smoke-test.sh
sed -n '1,130p' infra/docker-compose.test.yml
```

Em ambiente isolado aprovado, executar testes de backend e E2E conforme [runbook de validação](VALIDACAO_TESTES.md). Registrar saldo antes/depois, identificadores fictícios da transação, HTTP esperado, idempotência, rollback e resultado. Para comportamento concorrente do agendador, exigir teste específico de locks e retry.

## 9. Matriz de resultados

| Camada | Evidência mínima | Resultado |
| --- | --- | --- |
| Código e Compose | SHA e `config --quiet` | PASS/FAIL |
| TLS | CA, SAN, `/tls-health` | PASS/FAIL |
| Frontend | `/` e `/login.html` HTTP 200 | PASS/FAIL |
| APIs | Auth, Accounts, Payments /health | PASS/FAIL |
| Banco | SQL 1 + schema correto | PASS/FAIL |
| Negócio | Saldos/ledger/idempotência em DB isolado | PASS/FAIL/SKIP |
| Prometheus | Targets up, séries atualizadas | PASS/WARN/FAIL |
| Alloy/Loki | Eventos novos consultáveis | PASS/WARN/FAIL |
| Grafana | Datasources e dashboards consultáveis | PASS/WARN/FAIL |
| Zabbix | Host, itens com timestamp recente | PASS/WARN/FAIL |
| MITRE | Receiver/autorização/webhooks **se ativado** | PASS/SKIP/FAIL |

## 10. Conclusão, riscos e próxima evolução

Somente declarar **funcionamento completo da transação** quando as provas do fluxo de negócio, persistência, leitura e idempotência forem positivas, não apenas quando os healthchecks responderem. O tráfego HTTP interno entre containers **não tem criptografia ponta a ponta nem pós-quântica por usuário** na configuração atual; TLS é terminado no `tls-edge`. Antes de propor criptografia pós-quântica para mensagens/transações, defina modelo de ameaça, quais dados precisam de confidencialidade/integridade entre usuários, gestão/rotação de chaves, compatibilidade, auditoria e testes de recuperação. A introdução de PQC não substitui controles transacionais, MFA, TLS e autorização.

**Referências:** [Mapeamento técnico dos componentes](../MAPA_COMPONENTES_CONFIGURACOES_MAIN.md), [Runbook de observabilidade](OBSERVABILIDADE.md), [Playbook de transações](../playbooks/TRANSACOES_FALHANDO.md), [Backups](BACKUP_RESTAURACAO.md).
