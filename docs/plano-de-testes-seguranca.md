# Plano de testes de segurança e resiliência — Banco Aurora

## Regras de execução

Execute somente no ambiente de demonstração próprio, com dados sintéticos. O sistema não é um banco real. Não aponte os comandos de teste para serviços externos ou sistemas de terceiros. Faça cópia de segurança antes de testar migrações ou restaurações destrutivas.

## Testes locais reexecutáveis

Execute a partir da raiz do repositório:

| Comando | Evidência esperada |
|---|---|
| `docker compose -f infra/docker-compose.yml config --quiet` | Compose renderiza sem erros |
| `bash scripts/test-firewall.sh` | health, bloqueio de métricas, arquivos sensíveis e métodos proibidos |
| `bash scripts/test-network.sh` | redes, IPAM, isolamentos, healthchecks, réplicas mínimas, Prometheus, Loki e Zabbix |
| `bash scripts/smoke-test.sh` | cadastro/login, saldo, transferência, pagamento, extrato e autorização de comprovante |
| `bash scripts/test-backup-restore.sh` | archive PostgreSQL legível e restauração em banco temporário com contagem de clientes preservada |
| `docker run --rm -v "$PWD/monitoring/prometheus:/etc/prometheus:ro" --entrypoint promtool prom/prometheus:v3.13.5 test rules /etc/prometheus/alert-tests.yml` | regra de falha de login disparada por séries sintéticas de teste |
| `docker compose -f infra/docker-compose.yml -f infra/docker-compose.autoscaling-test.yml --profile autoscaling up -d --build && bash scripts/test-autoscaling.sh` | autoscaler real aumenta auth-service de 2 para 3 réplicas e retorna para 2 |
| `bash scripts/test-load-balancing.sh` | requisições HTTP de sucesso observadas em pelo menos dois upstreams do frontend |
| `python3 scripts/collect-baseline.py --duration-seconds 300 --interval-seconds 15` | amostra JSONL datada com min/média/p95/máx para métricas disponíveis; exige disponibilidade de aplicações e `pg_up` |
| `bash scripts/test-incident-replica-failure.sh` | perda de réplica detectada, alerta firing, recuperação e MTTD/MTTR medidos na execução |

O teste de autoscaling usa limiares e janela de RPS acelerados apenas no arquivo de override de teste; não substitui os limiares normais do Compose.

## Outros testes que devem permanecer no ciclo

- Testes unitários e de integração do backend contra PostgreSQL temporário: ver `apps/backend/README.md` e `infra/docker-compose.test.yml`.
- Testar replay da mesma `Idempotency-Key`, saldo insuficiente, transferências concorrentes e acesso a comprovante de outro titular.
- Simular falha de uma réplica e verificar recuperação pelo Compose sem desligar o host; `scripts/test-incident-replica-failure.sh` automatiza este cenário e imprime os valores medidos.
- Inspecionar `/api/v1/targets`, `/api/v1/alerts`, o dashboard e a UI do Zabbix; alertas visíveis na UI não implicam notificação externa configurada.
- A CI gera os artefatos `frontend-dependency-audit` (npm audit + package-lock resolvido) e `trivy-image-scan` para imagens próprias. Por enquanto os scanners são informativos/não bloqueantes: revisar findings, falsos positivos e correções antes de definir um gate obrigatório.
- Revisar retenção, uso de disco e possibilidade de restauração dos volumes Prometheus/Grafana/Loki/Zabbix. A cópia de backup no próprio PC não protege contra perda total do PC/disco.

## Evidências de incidente

Registre data/hora, SHA da branch, comando executado, falha injetada, alertas observados, MTTD/MTTR, logs sanitizados e resultado pós-recuperação. Nunca publique segredos ou dados pessoais reais. O relatório `docs/incidente-simulado.md` diferencia resultados medidos de cenários apenas planejados.
