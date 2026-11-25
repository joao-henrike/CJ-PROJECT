# Grafana — dashboards, datasources e provisionamento

> **Versão declarada:** `grafana/grafana:13.2.4`; plugin Zabbix `alexanderzobnin-zabbix-app@6.10.1` por `GF_PLUGINS_PREINSTALL_SYNC`. Fonte: [Compose](../../infra/docker-compose.yml), [provisioning](provisioning/), [índice de monitoramento](../README.md).

## 1. Posicionamento no CJ-PROJECT

Grafana é **visualização**, não a fonte de verdade das transações, métricas ou logs. Os dados vêm de Prometheus, Loki e Zabbix, pela rede `observability_net`. O frontend do banco em `https://cjbank.com` é independente da UI Grafana em **`http://127.0.0.1:3001`**.

| Propriedade | Configuração |
| --- | --- |
| Imagem | `grafana/grafana:13.2.4` |
| Portas | `127.0.0.1:3001 → grafana:3000` |
| Volume de estado | `grafana_data:/var/lib/grafana` |
| Provisioning | `../monitoring/grafana/provisioning:/etc/grafana/provisioning:ro` |
| Redes | `observability_net` |
| Dependências | Prometheus iniciado, Loki iniciado, `zabbix-bootstrap` com exit `0` |
| Cadastro | `GF_USERS_ALLOW_SIGN_UP=false` |
| Administrador | `GRAFANA_ADMIN_USER`, `GRAFANA_ADMIN_PASSWORD` do `infra/.env` |
| Plugin | `alexanderzobnin-zabbix-app@6.10.1` |
| Hardening overlay | read-only FS, tmpfs `/tmp`, `cap_drop: ALL`; volume de dados gravável |

**Nunca exponha a porta 3001 sem TLS, controles de acesso e revisão de autenticação.**

## 2. Datasources e credenciais

Arquivo [`provisioning/datasources/datasources.yml`](provisioning/datasources/datasources.yml):

| Nome / UID | Tipo | URL dentro do Docker | Observação |
| --- | --- | --- | --- |
| `Prometheus` / `prometheus` | Prometheus | `http://prometheus:9090` | Padrão `isDefault: true` |
| `Loki` / `loki` | Loki | `http://loki:3100` | Logs LogQL de Alloy |
| `Zabbix` / `zabbix` | Plugin Zabbix | `http://zabbix-web:8080/api_jsonrpc.php` | Login `grafana_reader`; password via `secureJsonData` |

Config do Zabbix: `trends=true`, `trendsFrom=7d`, `trendsRange=4d`, `cacheTTL=1h`. A senha `ZABBIX_GRAFANA_PASSWORD` vem do ambiente; não registrar o valor. [`provisioning/plugins/zabbix.yml`](provisioning/plugins/zabbix.yml) habilita o app. Plugin instalado não garante itens/hosts do Zabbix funcionando.

## 3. Dashboards versionados

O [provider](provisioning/dashboards/dashboards.yml) usa nome `Painel de Governanca`, org ID 1, pasta `Banco Aurora`, refresh de arquivo **30s**, caminho `/etc/grafana/provisioning/dashboards/json`, `disableDeletion=false`.

| JSON | Título | Painéis | Formato |
| --- | --- | ---: | --- |
| [`overview.json`](provisioning/dashboards/json/overview.json) | Banco Aurora — Visao Geral (v0.1) | 9 | Dashboard JSON legado |
| [`disponibilidade-servicos.json`](provisioning/dashboards/json/disponibilidade-servicos.json) | Banco Aurora — Disponibilidade dos Serviços | 10 | `dashboard.grafana.app/v2` |
| [`transacoes-bancarias.json`](provisioning/dashboards/json/transacoes-bancarias.json) | Banco Aurora — Transações Bancárias | 8 | `dashboard.grafana.app/v2` |

| [`pqc-security.json`](provisioning/dashboards/json/pqc-security.json) | CJ BANK — Segurança Pós-Quântica | 24 | Dashboard JSON legado |
| [`capacity.json`](provisioning/dashboards/json/capacity.json) | Banco Aurora — Capacidade e Concorrência | 10 | Dashboard JSON legado |
| [`observability-health.json`](provisioning/dashboards/json/observability-health.json) | CJ BANK — Saúde da Observabilidade | 24 | Dashboard JSON legado |

| [`postgres-zabbix.json`](provisioning/dashboards/json/postgres-zabbix.json) | CJ BANK — PostgreSQL do Zabbix | 7 | Dashboard JSON legado |

| [`nginx-edge.json`](provisioning/dashboards/json/nginx-edge.json) | CJ BANK — Nginx e Borda HTTP | 10 | Dashboard JSON legado |

| [`tls-blackbox.json`](provisioning/dashboards/json/tls-blackbox.json) | CJ BANK — HTTPS e Certificados | 7 | Dashboard JSON legado |

**Total: 109 painéis declarados**, incluindo status de APIs, tráfego/erros/latência HTTP, CPU/memória cAdvisor, resultados de transações, login e logs Loki. **Atenção:** os dashboards em schema v2 diferem do JSON clássico do provisioning por arquivo; a importação efetiva e compatibilidade com Grafana 13 precisam ser comprovadas pelos scripts de validação e pela UI, não só pelo JSON.

## 4. Operação e verificação

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps grafana prometheus loki zabbix-bootstrap zabbix-web
dc logs --tail=120 grafana
curl --noproxy '*' -fsS http://127.0.0.1:3001/api/health
python3 scripts/validate-grafana-provisioning.py
# O teste de dashboards via API requer credenciais disponibilizadas no ambiente
# sem colocá-las em URL ou em argumentos de linha de comando.
```

Abrir Grafana → **Connections → Data sources** e executar `Save & test` em cada fonte; depois **Dashboards → Banco Aurora** e abrir todos os 109 painéis, conferindo consultas retornando dados no período escolhido. A disponibilidade de `/api/health` não prova que o Zabbix bootstrap terminou.

## 5. Diagnóstico e boas práticas

- Grafana não inicia: inspecione `zabbix-bootstrap` (condição `service_completed_successfully`), plugin, permissões de `grafana_data` e logs.
- Painéis em branco: verifique Prometheus `/api/v1/targets`, Loki `/ready` e Zabbix Latest data; não assuma coleta por ver o painel.
- Datasource Zabbix falha: confirmar `grafana_reader`, variável de segredo e API JSON-RPC na rede observability.
- Dashboard v2 não aparece: executar verificação de importação compatível com schema v2 e não editar manualmente os JSONs sem teste.
- Não apagar `grafana_data`; o volume inclui estado/provisionamento persistente, usuários e configurações.

Ver [runbook de observabilidade](../../docs/runbooks/OBSERVABILIDADE.md) e [playbook de dashboard indisponível](../../docs/playbooks/GRAFANA_SEM_DADOS.md).

### Regressão de provisionamento (24/11/2026)

O commit ce5504a contém 85 painéis. Na auditoria local, as seis novas consultas MITRE passaram por Prometheus e Grafana API, mas o dashboard importado ainda tinha 18 de 24 painéis. O auditor espera a convergência dos IDs e aceita `--reload-grafana-provisioning` para recarregar explicitamente apenas o provisionamento de dashboards pela API de administração local. Antes da recarga, confere a validação estrutural e os arquivos JSON vistos dentro do container. A opção não reinicia serviços e não modifica volumes diretamente; o provisionamento pode substituir edições de UI não versionadas conforme a política do provider. A contagem de IDs e expressões continua obrigatória. A recarga ainda requer teste local.

A regressão do commit 8dc04ae (24/11/2026 21:34 -03:00) confirmou recarga administrativa, 6 dashboards, 85 painéis e correspondência de expressões; 85 consultas por duas rotas sem erros de execução, 20 resultados NO_DATA na janela. Conferência visual pendente.


### PostgreSQL do Zabbix

O dashboard `cjbank-postgres-zabbix` contém sete painéis derivados de `up`, `pg_up`, `pg_stat_database_numbackends`, `pg_stat_database_xact_commit`, `pg_stat_database_blks_hit` e `pg_stat_database_blks_read`. As famílias foram comprovadas na auditoria de 24/11/2026 às 21:40 (-03:00). As consultas do novo dashboard ainda precisam de regressão, inclusive a razão de cache com denominador positivo. Não confundir commits do banco Zabbix com transações financeiras. Não há dados simulados.

Regressão PostgreSQL dashboard 24/11/2026 21:44 (-03:00), commit 5fed7d6: 337 PASS, zero FAIL, 5 GAP; 7 dashboards, 92 painéis e 92 consultas por duas rotas; sete consultas PostgreSQL PASS em ambas, IDs e expressões importadas conferidos. Recarga Grafana PASS. Conferência visual e demais lacunas continuam pendentes.

Regressão 24/11/2026 21:50 (-03:00), commit a898688: 374 PASS, zero FAIL, 4 GAP; 14 jobs, 21 targets UP e 14 regras saudáveis/inativas; 8 famílias Nginx, cada uma com quatro séries e componentes identificados; 248 séries no job, quatro exporters sem portas publicadas, HTTPS tls-health OK e /stub_status HTTP 404 no listener HTTPS. Loki registrou quatro linhas por exporter. Os 92 painéis anteriores permaneceram importados e as 92 consultas sem erros de execução (20 resultados NO_DATA em duas rotas). O teste não comprova isolamento de todas as origens nem disparo efetivo da nova regra.

### Nginx e Borda HTTP

O dashboard cjbank-nginx-edge usa dez consultas para disponibilidade de scrape/status, conexões ativas, ociosas, leitura, escrita, taxas de aceitação/atendimento e requisições HTTP (taxa e contador). Separa componentes; não soma saltos como tráfego único. Taxas incluem healthchecks e scrapes. Ausência de coleta não é substituída por zero. A coleta foi homologada; importação, consultas derivadas e renderização do novo dashboard aguardam regressão.

Regressão 24/11/2026 21:53 (-03:00), commit fb3ecec: 395 PASS, zero FAIL, 4 GAP, 8 dashboards e 102 painéis sincronizados, 102 consultas por duas rotas. Nginx: 8 consultas PASS e 2 ZERO com amostras nas duas rotas; importação e expressões confirmadas. Inspeção visual pendente.

Regressão 24/11/2026 22:01 (-03:00), commit abf20a0: 415 PASS, zero FAIL, 3 GAP; 17 jobs, 24 targets UP, 16 regras saudáveis/inativas. As duas sondas HTTPS retornaram probe_success=1, HTTP 200, probe_http_ssl=1, validade restante da cadeia 59,86 dias. Durações pontuais: 0,271927 s (tls-health) e 0,0102276 s (auth/health). Blackbox sem portas publicadas, cinco registros Loki em 30 minutos. Os 102 painéis anteriores permaneceram importados, com 102 consultas por duas rotas e 20 resultados NO_DATA. Teste independente OpenSSL híbrido PASS. Não demonstra disponibilidade externa, todas as réplicas auth, disparo efetivo dos alertas ou renderização visual.

### HTTPS e Certificados

Dashboard cjbank-tls-blackbox: sete painéis para scrape do exporter, sucesso das sondas, HTTPS, código HTTP, duração, dias restantes da cadeia apresentada e percentual de sucesso entre sondas coletadas em cinco minutos. O percentual não é SLA e não conta scrapes ausentes; a disponibilidade do exporter deve ser avaliada separadamente. Nenhuma métrica ausente é substituída por zero. Painéis usam famílias já verificadas; consultas derivadas, importação e renderização aguardam regressão. Em perfil HTTP puro, é esperado não haver séries Blackbox HTTPS.
