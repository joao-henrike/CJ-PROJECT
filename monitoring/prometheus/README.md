# Prometheus — métricas, séries e regras de alerta

> **Imagem local:** [Dockerfile](Dockerfile) com base `prom/prometheus:v3.13.5`. Fontes: [scrapes](prometheus.yml), [regras](alert-rules.yml), [Compose](../../infra/docker-compose.yml).

## Responsabilidades e configuração

- Endpoint host: `http://127.0.0.1:9090`; endpoint interno: `http://prometheus:9090`.
- Imagem local baseada em `v3.13.5`; rede `bank_net` e `observability_net`; volume `prometheus_data:/prometheus` para TSDB.
- Inicialização: `--config.file=/etc/prometheus/prometheus.yml`, `--storage.tsdb.path=/prometheus`, `--storage.tsdb.retention.time=15d`, `--web.enable-lifecycle`.
- `global.scrape_interval: 15s`; `evaluation_interval: 15s`; `external_labels: projeto=painel-governanca-cibersegurança, cenario=banco`.
- Jobs (em `scrape_configs`): `prometheus`, `node-exporter`, `cadvisor`, `frontend`, `auth-service`, `accounts-api`, `payments-service`, `alertmanager`, `grafana`, `loki`, `alloy`, `mitre-receiver`, `postgres-exporter`, `nginx-exporter`.
- Aplicação exporta métricas HTTP `bank_http_requests_total`, `bank_http_request_duration_seconds`, e indicadores de login/transferência. Nginx usa exporter dedicado por componente (stub_status), coleta pendente de regressão.
- Alertmanager é `alertmanager:9093`; regras carregadas em `/etc/prometheus/alert-rules.yml` (arquivos incorporados à imagem, 0444).

## Quatorze regras declaradas

| Grupo | Alerta | Expressão/limiar | Sustentação |
| --- | --- | --- | --- |
| disponibilidade | `ServicoIndisponivel` | `up` dos serviços FastAPI/web = 0 | 30s |
| disponibilidade | `ServidorIndisponivel` | `up{job="node-exporter"}=0` | 30s |
| transacional | `TaxaDeErroAltaTransferencias` | Falhas / total maior que 0,2 em 5m | 2m |
| transacional | `PicoDeAutenticacoesMalsucedidas` | Falhas login por segundo maior que 0,5 | 1m |
| transacional | `TaxaDeErrosHTTPAlta` | 5xx >5% e RPS >0,2 | 2m |
| transacional | `AltaLatenciaAPI` | P95 da latência HTTP >1s | 5m |
| infraestrutura | `ContainerAltoUsoCPU` | >0,9 CPU (aprox. 1 núcleo) | 5m |

| pqc | `PQCReceiptSigningErrors` | incremento de erros de assinatura em 5m > 0 | 30s |
| capacidade | `BackendAdmissionSaturation` | requisições admitidas/capacidade > 85% | 2m |
| capacidade | `BackendDatabasePoolTimeout` | incremento de timeouts do pool em 5m > 0 | 1m |
| observabilidade | `ObservabilityScrapeUnavailable` | scrape falho ou série up ausente de Alertmanager, Grafana, Loki, Alloy, MITRE ou PostgreSQL exporter | 1m |
| observabilidade | `ApplicationTargetsMissing` | nenhum target descoberto para um job da aplicação | 1m |
| observabilidade | `ZabbixPostgresUnavailable` | pg_up=0 ou série ausente | 1m |
| observabilidade | `NginxStatusUnavailable` | exporter/status indisponível ou série obrigatória ausente | 1m |

**Não confunda expressão declarada e alerta disparado.** Por exemplo, a expressão de erro de transferências divide contadores: se não existirem eventos no período, pode resultar em vetor vazio. Para réplicas, alvos por nome de serviço não garantem captura de cada réplica.

## Operação e verificação

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps prometheus
dc logs --tail=100 prometheus
curl --noproxy '*' -fsS http://127.0.0.1:9090/-/ready
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/targets
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/rules
curl --noproxy '*' -fsSG --data-urlencode 'query=up' \
  http://127.0.0.1:9090/api/v1/query
```

No navegador, `http://127.0.0.1:9090/targets` e `/alerts`. Datasource Grafana [configurado](../grafana/README.md) com UID `prometheus`; `isDefault: true`. A API `--web.enable-lifecycle` aumenta a superfície de gestão: mantenha bind loopback e nunca exponha o laboratório.

## Falhas e mitigação

- `up=0`: consulte `dc ps <serviço>`, `dc logs --tail=100 <serviço>`, DNS no `bank_net`, HTTP `/metrics`.
- Séries faltando apesar do serviço saudável: verifique roteamento, name DNS e qual réplica foi scrapeada; não conclua que todos os containers estão instrumentados.
- `/api/v1/rules` vazio: verifique a imagem local e `alert-rules.yml`, configuração e logs de parsing.
- Grafana vazio: consultar datasource e PromQL no Explore antes de alterar dashboard.
- TSDB sem dados: verificar espaço/volume `prometheus_data`; não remover para resolver.

Ver [runbook de observabilidade](../../docs/runbooks/OBSERVABILIDADE.md) e [playbook de alertas](../../docs/playbooks/ALERTA_PROMETHEUS.md).

### Recuperar erro de leitura da configuração

O Dockerfile copia exclusivamente os dois YAML versionados com proprietário root e modo 0444, preservando o usuário não privilegiado original. Para atualizar, use `dc build prometheus`, valide com `dc run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml` e `dc up -d --no-deps prometheus`. O volume `prometheus_data` permanece intacto. Recompile após editar os YAML; reload sozinho não substitui arquivos incorporados. Não altere permissões de segredos ou volumes para corrigir esse erro.

### Expansão de 24/11/2026

Os endpoints nativos foram consultados pela rede interna: Alertmanager 120, Grafana 501, Loki 373 e Alloy 98 famílias. São 1092 famílias expostas, não contagem de séries armazenadas. A expansão para onze jobs requer rebuild e validação dos targets e regras em execução. As regras de ausência detectam a perda completa de um job; perda parcial de réplicas exige fonte independente de quantidade desejada. O Alertmanager não consegue entregar notificações enquanto ele próprio estiver indisponível; alertas locais não substituem monitoramento externo. Nenhuma porta nova foi publicada.

Expansão MITRE: 12 jobs, baseline local de 16 targets e 12 regras; coleta anterior 11 jobs/15 targets aprovada. Novo job exige rebuild e regressão.

### PostgreSQL do Zabbix

13 jobs, 17 targets esperados e 13 regras após implantação. `postgres-exporter` distingue saúde HTTP do exporter e conexão ao banco via `pg_up`; métricas de `pg_stat_database` são coletadas com conta dedicada. Nenhuma porta nova publicada. Ver documentação Zabbix. A coleta nova aguarda regressão local.

Regressão 24/11/2026 21:40 (-03:00), commit 31f16cf: 13 jobs, 17 targets UP, 13 regras saudáveis; PostgreSQL pg_up=1 e quatro famílias pg_stat_database validadas para zabbix. O dashboard PostgreSQL usa essas famílias e aguarda validação de suas consultas derivadas.


### Nginx — expansão de coleta

Quatro exporters v1.5.1 no perfil HTTPS, três no HTTP. Cada instância coleta stub_status do firewall, gateway, standby ou TLS edge. Porta 8083 não publicada, allow somente 172.30.70.0/24 da rede interna nginx_metrics_net; demais origens negadas. Rota /stub_status nos listeners normais responde 404. Exporters sem portas publicadas e sem acesso direto às redes transacionais, ligados à rede dedicada e observability_net. A rede dedicada dá alcance aos listeners Nginx, não a serviços de banco. Não usar como rede de clientes. Verificar sobreposição de sub-redes antes da implantação. Prometheus: 14 jobs, 20 targets no HTTP ou 21 no HTTPS, 14 regras. TLS edge descoberto por DNS quando ativo; ausência total desse alvo opcional precisa ser verificada pelo auditor independente. Métricas: nginx_up, conexões aceitas/ativas/atendidas/lendo/escrevendo/aguardando e total de requisições. Contadores incluem healthchecks e scrapes; não equivalem a tráfego financeiro. Nginx OSS stub_status não fornece latências nem códigos HTTP por rota; logs e métricas de app continuam necessários. Não há mock. Implantação, isolamento e consultas ainda precisam de validação local. Upstream: https://github.com/nginx/nginx-prometheus-exporter/tree/v1.5.1.

Regressão 24/11/2026 21:50 (-03:00), commit a898688: 374 PASS, zero FAIL, 4 GAP; 14 jobs, 21 targets UP e 14 regras saudáveis/inativas; 8 famílias Nginx, cada uma com quatro séries e componentes identificados; 248 séries no job, quatro exporters sem portas publicadas, HTTPS tls-health OK e /stub_status HTTP 404 no listener HTTPS. Loki registrou quatro linhas por exporter. Os 92 painéis anteriores permaneceram importados e as 92 consultas sem erros de execução (20 resultados NO_DATA em duas rotas). O teste não comprova isolamento de todas as origens nem disparo efetivo da nova regra.

Regressão 24/11/2026 21:53 (-03:00), commit fb3ecec: 395 PASS, zero FAIL, 4 GAP, 8 dashboards e 102 painéis sincronizados, 102 consultas por duas rotas. Nginx: 8 consultas PASS e 2 ZERO com amostras nas duas rotas; importação e expressões confirmadas. Inspeção visual pendente.


### Blackbox HTTPS (perfil opcional)

A expansão usa prom/blackbox-exporter:v0.27.0 com módulos em blackbox.yml e CA pública local, sem montar chave privada. O perfil HTTPS exige infra/.local-ca/ca.crt legível pelo usuário 65534 e certificado válido para cjbank.com. Sem CA não iniciar o serviço; não desabilitar a verificação. Sondas internas para https://tls-edge/tls-health (200 e corpo tls-ok) e https://tls-edge/api/auth/health (200), Host e SNI cjbank.com, sem redirects, timeout 8s. A segunda verifica o caminho pela borda, firewall, gateway e uma réplica de autenticação, não todas as réplicas nem login. A versão mínima TLS12 preserva compatibilidade com overlay não-PQC; a negociação híbrida segue teste OpenSSL separado. Exporter sem portas publicadas, redes client_net e observability_net; API de probe deve permanecer acessível apenas a serviços confiáveis dessas redes. Monitoramento interno não comprova DNS público, bind do host ou acesso externo. Três jobs via DNS opcional: blackbox-exporter, blackbox-tls, blackbox-bank-https; 17 jobs/24 targets ativos no HTTPS e 16 regras declaradas. No HTTP puro, ausência dos três alvos é esperada; alerta de ausência depende de observação da borda Nginx, portanto perda simultânea de todas as fontes opcionais exige verificação independente. Alerta de expiração usa a data mínima da cadeia apresentada. Coleta e regras novas aguardam regressão. Upstream: https://github.com/prometheus/blackbox_exporter/tree/v0.27.0.

Regressão 24/11/2026 22:01 (-03:00), commit abf20a0: 415 PASS, zero FAIL, 3 GAP; 17 jobs, 24 targets UP, 16 regras saudáveis/inativas. As duas sondas HTTPS retornaram probe_success=1, HTTP 200, probe_http_ssl=1, validade restante da cadeia 59,86 dias. Durações pontuais: 0,271927 s (tls-health) e 0,0102276 s (auth/health). Blackbox sem portas publicadas, cinco registros Loki em 30 minutos. Os 102 painéis anteriores permaneceram importados, com 102 consultas por duas rotas e 20 resultados NO_DATA. Teste independente OpenSSL híbrido PASS. Não demonstra disponibilidade externa, todas as réplicas auth, disparo efetivo dos alertas ou renderização visual.

### Autoscaler no host

O job node-exporter coleta os snapshots `cjbank_autoscaler_*` via textfile collector, sem adicionar novo job. Ver [política e operação](../../docs/escalabilidade/autoscaling.md). O snapshot deve estar fresco; não confundir recomendação com escala aplicada. A coleta e a decisão dos quatro serviços aguardam regressão local; atuação real e dashboard especializado pendentes.

### Correção de cobertura do workload

Primeira observação (commit d5206dc): 3 testes passaram; Auth e Accounts recomendaram manter 2 réplicas; Frontend e Payments ficaram SKIP por métricas incompletas. Capacidade observada: 32 conexões de pools, máximo 151, reserva 20 e MemAvailable 4362 MiB. O bloco de comandos terminou após a publicação, antes de cat/auditoria. O controlador agora fecha stdin dos subprocessos e informa a etapa da falha sem imprimir dados sensíveis. As séries HTTP por rota são criadas sob demanda; a ausência de tráfego não deve ser inferida por preencher séries ausentes com zero. O novo contador `bank_http_workload_requests_total{servico}` é inicializado em zero por processo no frontend e nos três backends e incrementado somente para respostas reais fora de /health e /metrics (inclui erros e rotas não casadas). O controlador exige contador fresco e rate calculável para cada réplica saudável; após recriação aguarde ao menos dois scrapes. A saturação exige série por réplica backend. Não há geração de tráfego nem ajuste automático nesta rodada. Rebuild dos quatro serviços necessário; validar uma implantação por vez. Testes e regressão local pendentes.
