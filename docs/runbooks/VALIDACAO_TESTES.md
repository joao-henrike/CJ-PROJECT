# Runbook — testes e evidências do CJ-PROJECT

**Objetivo:** verificar configuração, CI, serviços, TLS, APIs e telemetria de forma reproduzível. **Separar testes de leitura de operações que escrevem no ledger.** Nunca usar dados bancários reais.

## Pré-condições

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || { echo "ERRO: configure infra/.env"; exit 1; }
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
git rev-parse --short HEAD
git status -sb
dc config --quiet
dc ps
```

## Testes seguros após inicialização

```bash
bash scripts/test-cjbank-local.sh
bash scripts/validate-cjbank-total.sh
python3 scripts/validate-grafana-provisioning.py
```

`validate-cjbank-total.sh` cobre 12 domínios com `PASS/FAIL/WARN/SKIP`; os scripts não comprovam navegação interativa no Firefox. `SKIP` não equivale a PASS.

## Testes que requerem ambiente segregado ou revisão

| Script/componente | Impacto e cuidados |
| --- | --- |
| `scripts/validate-e2e.sh` | **Usa o Compose base e a base ativa por padrão**; cria usuário/conta, sessão, Pix, tenta pagamento e executa cleanup SQL. Exige uma stack completa separada; `docker-compose.test.yml` sozinho não isola esse script |
| `scripts/smoke-test.sh` | **Escreve em saldo seed `cliente1` e no ledger sem cleanup**. Não executar no ambiente persistente para auditoria apenas de leitura |
| `CJ_DEEP=1 bash scripts/validate-cjbank-total.sh` | Teste backend adicional em banco temporário; build consome recursos |
| `infra/docker-compose.test.yml` | MariaDB efêmero em tmpfs e pytest; nunca misturar volumes com Compose principal |
| `scripts/test-network.sh` | Executa probes de rede e logs; usar apenas quando autorizado no host |
| `scripts/test-frontend-motion.cjs` | Testa contratos JS e animação após mudanças visuais |
| GitHub Actions `.github/workflows/ci.yml` | Verificar resultado de execução por commit; YAML não prova sucesso |

Para os testes isolados, o arquivo `infra/docker-compose.test.yml` define o escopo e os nomes de serviços; confira antes do `up`. **Não execute `down -v` contra a stack principal.**

## Critérios de aceitação por área

- Git: SHA + branch `main`; alterações locais identificadas.
- Infra: `dc config --quiet`, serviços esperados `running/healthy`, job Zabbix bootstrap `Exited(0)`.
- TLS: CA e SAN válidos, `/tls-health` e `/` 200 **sem `-k`**.
- Frontend: index.html legível por usuário node não-root; testar landing/login/admin com autorização.
- Backend: auth, accounts, payments healths 200, sem erros não tratados; teste funcional somente com dados fictícios.
- Monitoramento: `up=1`, séries recentes, Loki com eventos, Zabbix Latest data, Grafana dashboards e logs.
- Segurança: segredos não versionados, `.env` 600, rate limiting e headers coerentes.
- Relatório: PASS/FAIL/WARN/SKIP e **evidências por SHA/data/ambiente**, sem dumps sensíveis.

## Documentação de resultados

Use uma tabela com `verificação | esperado | observado | status | commit | data | responsável`. O runbook não produz automaticamente um relatório de homologação; capture os resultados e aponte o arquivo de evidência. Ver [CI detalhada](../CI_TESTES_OPERACAO_MAIN.md) e [playbooks](../playbooks/README.md).
