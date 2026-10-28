# Arquitetura atual — CJ BANK / Banco Aurora

A arquitetura executável da branch JoaoH está resumida em [docs/current-state.md](current-state.md). Runtime principal: Docker Compose; Kubernetes é base de migração.

## Fluxo

~~~mermaid
flowchart TB
    Browser["Navegador"] -->|"HTTP :8080"| FW["Firewall Nginx"]
    FW --> GW["Gateway Nginx"]
    GW --> FE["Frontend Express"]
    GW --> AUTH["auth-service / FastAPI"]
    GW --> ACC["accounts-api / FastAPI"]
    GW --> PAY["payments-service / FastAPI"]
    PAY -->|"encaminha transação e JWT"| ACC
    AUTH --> DB[("PostgreSQL transacional")]
    ACC --> DB
    LOAD["load-generator"] -->|"client_net interna"| FW
    FE -. "/metrics" .-> PROM["Prometheus"]
    AUTH -. "/metrics" .-> PROM
    ACC -. "/metrics" .-> PROM
    PAY -. "/metrics" .-> PROM
    NE["node-exporter"] -. scrape .-> PROM
    CAD["cAdvisor"] -. scrape .-> PROM
    PROM --> AM["Alertmanager"]
    DOCKER["Logs containers"] --> ALLOY["Alloy"] --> LOKI["Loki"]
    GRAF["Grafana"] --> PROM
    GRAF --> LOKI
    GRAF --> ZWEB["Zabbix Web/API"]
    ZAG["Zabbix Agent 2"] -->|"consultas read-only"| DB
    ZAG --> ZS["Zabbix Server"] --> ZDB[("PostgreSQL Zabbix")]
~~~

Accounts-api é dono dos saldos, transações, chaves Pix e agendamentos. Payments-service encaminha ao accounts-api, que registra no ledger único para BILLERS-0. O backend usa SQL parametrizado via psycopg assíncrono; não há ORM nem Redis/fila no runtime principal.

## Serviços

| Serviço | Responsabilidade |
|---|---|
| firewall | Nginx de borda, métodos/corpo/rate/conexões e URLs sensíveis |
| gateway/gateway-standby | Roteamento, DNS Docker, distribuição entre réplicas; standby manual |
| frontend | Entrega telas/assets e métricas HTTP; sem lógica financeira |
| auth-service | Login, cadastro, JWT, OAuth opcional; PostgreSQL via bank_app |
| accounts-api | Saldos, extratos, transferências, Pix, MFA, sessões, histórico, agendamentos |
| payments-service | Encaminha pagamento fictício; sem SQL direto |
| load-generator | Tráfego sintético pela client_net/firewall |
| Prometheus/Grafana/Alertmanager | Métricas, dashboard e alertas; sem receiver externo |
| Alloy/Loki | Coleta e consulta logs |
| Zabbix | Monitoramento PostgreSQL via Agent 2/pg_monitor |
| autoscaler | Escala Compose por RPS; opt-in e privilegiado |

## Redes

| Rede | CIDR | Uso |
|---|---|---|
| edge_net | 172.30.10.0/24 | Firewall e gateways |
| client_net | 172.30.20.0/24 | Interna, tráfego sintético |
| bank_net | 172.30.30.0/24 | Gateway, frontend e APIs |
| observability_net | 172.30.40.0/24 | Métricas, logs e UIs |
| data_net | 172.30.50.0/24 | Interna; banco e APIs com SQL |
| zabbix_net | 172.30.60.0/24 | Interna; banco/control plane Zabbix |

Endereços de containers são dinâmicos; nomes DNS Compose são a referência. CIDRs fixos devem ser ajustados se colidirem com VPN/LAN/outras redes Docker.

## Roteamento HTTP

- /api/auth/* para auth-service; remove /api/auth.
- /api/accounts/* para accounts-api; remove /api/accounts.
- /api/pix/* para accounts-api; rewrite para /pix/*.
- /api/payments/* para payments-service; remove /api/payments.
- Rotas /api desconhecidas retornam 404; métricas não são públicas.

Transferências usam locks ordenados, transações e Idempotency-Key. Agendamentos reservam saldo bloqueado e têm worker. Gateway standby é manual; PostgreSQL é instância única sem HA. Compose não publica TLS.

Testes: scripts/test-firewall.sh, scripts/test-network.sh, scripts/test-frontend-integration.cjs, infra/docker-compose.test.yml e scripts/validate-extreme.sh. CI é por commit; confira Actions. Testes automatizados não substituem browser E2E, revisão manual, scanner de dependências ou pentest.