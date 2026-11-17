# CJ Bank — arquitetura operacional atual

> **Escopo:** topologia Compose base documentada em 03/11/2026, ampliada em 14/11/2026 com o overlay HTTPS realmente executado no Debian. A referência [draw.io multipágina](../diagrams/CJ-Bank-Arquitetura-Atual.drawio) foi desenhada para o modo base e ainda não representa integralmente o TLS-edge local. A topologia atual HTTPS está detalhada no [guia de validações](../instalacao/https-local.md).

## Modo HTTPS local observado em 14/11/2026

```text
Firefox Debian -> /etc/hosts (cjbank.com = 127.0.0.1)
    -> HTTPS 127.0.0.1:443 -> tls-edge Nginx (SAN cjbank.com, CA privada)
    -> HTTP firewall:8082 -> gateway:80
        |-- / -> frontend:3000
        |-- /api/auth/* -> auth-service:3000 -> MariaDB
        |-- /api/accounts/* e /api/pix/* -> accounts-api:3000 -> MariaDB
        '-- /api/payments/* -> payments-service:3000 -> accounts-api
```

**Arquivos efetivos:** `infra/docker-compose.yml` + `infra/docker-compose.https.yml` + `infra/docker-compose.security.yml`, `apps/tls-edge/nginx.conf` e `infra/.env` não versionado. `scripts/up-cjbank-local.sh` ajusta a URL, cria mapeamento `/etc/hosts`, confia na CA do projeto no host e inicia os serviços, sem expor 443 fora de `127.0.0.1`. As portas de entrada HTTP 8080 e 8090 são removidas do host no overlay (continuam documentadas abaixo como **modo Compose base**). O HTTPS do navegador termina em `tls-edge`; o tráfego entre containers não usa mTLS.

**Evidência local:** rotas web e healths API retornaram 200 em `https://cjbank.com` com cadeia TLS e hostname confirmados pelo OpenSSL. Não houve teste completo de login Firefox nessa origem, nem de HA/load test. Para comandos e distinção entre evidências e testes pendentes: [HTTPS local CJ Bank](../instalacao/https-local.md).

## Visão da implantação

O host Docker executa o firewall Nginx (`firewall`) como entrada principal da aplicação, dois gateways Nginx internos (`gateway` e `gateway-standby`), o `frontend` Express, APIs FastAPI (`auth-service`, `accounts-api`, `payments-service`), MariaDB 11.4 e a stack de observabilidade. O `load-generator` faz requisições sintéticas pela própria borda. `autoscaler` e `mobile` exigem perfis Compose explícitos; o diretório `apps/portal` não integra a definição principal.

**No Compose base (sem overlay HTTPS)**, a porta 8080 do host é a entrada normal do navegador, via firewall para `gateway`; a 8090 expõe uma **via manual** para `gateway-standby`. Ambas têm bind em loopback por padrão. O frontend e as APIs escutam em 3000 **somente dentro do Docker**; os gateways em 80. A aplicação usa HTTP dentro das bridges e não inclui TLS de produção.

```text
Navegador --localhost:8080--> firewall:80 --edge_net--> gateway:80
                                                |-- /                -> frontend:3000
                                                |-- /api/auth/*      -> auth-service:3000 -> db:3306
                                                |-- /api/accounts/*  -> accounts-api:3000 -> db:3306
                                                |-- /api/pix/*       -> accounts-api:3000 -> db:3306
                                                '-- /api/payments/*  -> payments-service:3000
                                                                          | -> accounts-api:3000
Host --localhost:8090--> firewall:8081 --> gateway-standby:80 (manual)
```

**Escala declarada:** frontend 2, auth-service 2, accounts-api 2, payments-service 2. Gateway principal, standby, MariaDB e cada componente de monitoramento têm uma instância na configuração principal. O parâmetro `deploy.replicas` deve ser verificado contra a versão do Docker Compose no host.

## Redes e limites

| Rede | Sub-rede / gateway | `internal` | Serviços participantes e finalidade |
| --- | --- | --- | --- |
| `edge_net` | `172.30.10.0/24` / `172.30.10.1` | não | firewall, gateway, gateway-standby; entrada |
| `client_net` | `172.30.20.0/24` / `172.30.20.1` | **sim** | firewall, load-generator; tráfego sintético |
| `bank_net` | `172.30.30.0/24` / `172.30.30.1` | não | gateways, frontend, auth-service, accounts-api, payments-service, Prometheus, autoscaler opcional |
| `observability_net` | `172.30.40.0/24` / `172.30.40.1` | não | Prometheus, Alertmanager, node-exporter, cAdvisor, Grafana, Loki, Alloy, zabbix-web, autoscaler opcional |
| `data_net` | `172.30.50.0/24` / `172.30.50.1` | **sim** | db, auth-service, accounts-api, zabbix-agent2 |
| `zabbix_net` | `172.30.60.0/24` / `172.30.60.1` | **sim** | zabbix-db, zabbix-server, zabbix-web, zabbix-agent2, zabbix-bootstrap |

Os CIDRs são **redes Docker locais**, não CIDRs AWS nem IPs fixos dos containers. O DNS embutido do Docker em `127.0.0.11` é usado pelo gateway com `valid=10s` e destinos variáveis. A participação em duas redes é deliberada; não infira que `internal: true` bloqueie todo fluxo para containers dual-homed.

## Publicação de portas do host

**Com overlay HTTPS de domínio local:** entrada `127.0.0.1:443` → `tls-edge:443` → `firewall:8082`; sem publicação host `8080/8090`. A tabela seguinte lista as portas do **modo base** e dos serviços auxiliares, que não devem ser confundidos com o bind atual do frontend HTTPS.

| Destino | Host (padrão) | Porta interna | Notas |
| --- | --- | --- | --- |
| firewall principal | `127.0.0.1:8080` | 80 | `API_BIND_ADDRESS` pode alterar o bind |
| firewall standby | `127.0.0.1:8090` | 8081 | Failover **manual**, não automático |
| MariaDB | `127.0.0.1:3307` | 3306 | Administração/debug; app usa `db:3306` |
| Zabbix Web | `127.0.0.1:8082` | 8080 | Interface/admin e API para Grafana |
| Prometheus | `127.0.0.1:9090` | 9090 | Métricas |
| Alertmanager | `127.0.0.1:9093` | 9093 | UI/API |
| node-exporter | `127.0.0.1:9100` | 9100 | Métricas do host |
| cAdvisor | `127.0.0.1:18080` | 8080 | Containers |
| Grafana | `127.0.0.1:3001` | 3000 | Dashboards |
| Loki | `127.0.0.1:3100` | 3100 | Logs |
| Expo, perfil `mobile` | `127.0.0.1:8081` | 8081 | `MOBILE_DEV_BIND_ADDRESS` pode alterar bind |

Portas e interfaces efetivas dependem do arquivo `infra/.env`; nunca confundir loopback com acesso público. Em ambiente com host remoto ou celular, não usar `0.0.0.0` sem segmentar e restringir a rede.

## Componentes por plano

**Borda:** `apps/firewall/nginx.conf` filtra métodos, restringe corpo a 100 KiB, aplica rate limiting (auth 5 req/s/IP; APIs gerais 30 req/s/IP), responde CORS somente para origens Expo Web locais e bloqueia `/metrics` e documentação de framework. `apps/gateway/nginx.conf` reescreve prefixos e encaminha por DNS Docker. **Um firewall e um banco único permanecem pontos únicos de falha.**

**Aplicação:** `frontend` Express distribui arquivos estáticos e métricas. `auth-service` gerencia usuários, JWT e sessões. `accounts-api` detém saldos, ledger, Pix, cartões fictícios, MFA, perfil e agendamentos. `payments-service` repassa o JWT e delega pagamentos à Accounts API. Nenhuma segunda base transacional é criada.

**Dados:** `db` é MariaDB 11.4 (volume `mariadb_data`). `zabbix-db` é PostgreSQL 16 dedicado exclusivamente a **configuração e histórico do Zabbix** (volume `zabbix_db_data`). Os outros volumes persistentes incluem Prometheus, Grafana, Loki, Alloy e node_modules do perfil mobile; não há replicação de banco nem backup agendado declarado.

**Observabilidade:** Prometheus coleta serviços e exporters, Alertmanager recebe regras, Grafana reúne fontes Prometheus/Loki/Zabbix. Alloy obtém stdout/stderr pelo socket do Docker e os envia ao Loki. O Zabbix Agent 2 consulta MariaDB com `zbx_monitor`, e Zabbix Server o supervisiona na rede própria. Grafana usa API do Zabbix Web. Veja [observabilidade](../observabilidade/arquitetura.md).

## Dependências externas e modos alternativos

- Google OAuth é **opcional**; depende de Client ID/Secret e URL de callback.
- Provedor HTTP SMS é **opcional**; sem configuração o envio real de código não está disponível.
- Expo mobile é perfil `mobile`, não backend transacional adicional. NFC NDEF requer *development build* nativo; não é EMV.
- `autoscaler` é perfil `autoscaling` e monta `/var/run/docker.sock`, acesso extremamente sensível.
- `k8s/` contém manifests de referência, não prova de Kubernetes em operação. Não há Terraform, VPC, ALB, ECS, RDS ou ECR na implantação Compose documentada.

## Disponibilidade e observabilidade: limites reais

- `gateway-standby` não alterna automaticamente quando o principal falha.
- MariaDB, firewall e vários componentes observáveis têm uma única instância.
- O `/health` do payments-service apenas confirma que o processo responde, sem testar a Accounts API.
- `monitoring/prometheus/prometheus.yml` usa targets estáticos por nome de serviço; isso **não comprova scrape individual por réplica**. Há PR para corrigir descoberta de réplicas, ainda não tratado aqui como integrado.
- `accounts-api/main.py` inicia um worker de transferências agendadas por processo; como o Compose declara duas réplicas, revise a concorrência do worker e a atomicidade no banco antes de assumir processamento exatamente uma vez.
- O Alertmanager não tem destino de notificação externa no perfil padrão.
- Testes passados não comprovam esta versão no ambiente atual. Consulte [matriz de validação](../qualidade/matriz-de-validacao.md).

## Arquivos-fonte

`infra/docker-compose.yml`; `infra/docker-compose.https.yml`; `infra/docker-compose.security.yml`; `infra/.env.example`; `scripts/up-cjbank-local.sh`; `scripts/dev-ca.sh`; `scripts/trust-dev-ca.sh`; `scripts/up-https.sh`; `apps/tls-edge/nginx.conf`; `apps/firewall/nginx.conf`; `apps/gateway/nginx.conf`; `apps/backend/*`; `db/mariadb/001_schema.sql`; `monitoring/**`; `logging/**`; `apps/mobile/README.md`.
