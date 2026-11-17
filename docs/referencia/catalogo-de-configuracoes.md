# CJ-PROJECT — mapa integral dos componentes e da configuração da main

> Revisão estática: 16/11/2026. **Fonte de verdade:** arquivos versionados na `main`. O relatório distingue configuração declarada, implementação de código e operação realmente comprovada. Não foi executado Docker, navegador, API, banco ou CI do computador do usuário nesta auditoria. Comandos podem exigir adaptação a redes locais e versões de Compose.

## 1. Arquitetura efetiva no modo HTTPS local

```mermaid
flowchart TD
  Browser["Firefox: https://cjbank.com"] --> Host["/etc/hosts -> 127.0.0.1:443"]
  Host --> TLS["tls-edge Nginx TLS 1.2/1.3"]
  TLS --> Firewall["firewall:8082 interno"]
  Firewall --> GW["gateway:80"]
  GW --> FE["frontend Express:3000 x2"]
  GW --> AUTH["auth-service FastAPI:3000 x2"]
  GW --> ACC["accounts-api FastAPI:3000 x2"]
  GW --> PAY["payments-service FastAPI:3000 x2"]
  PAY --> ACC
  AUTH --> DB[("MariaDB:3306")]
  ACC --> DB
  DB --- AGENT["Zabbix Agent 2"]
  AGENT --> ZBX["Zabbix Server"]
  ZBX --> ZPG[("Postgres Zabbix")]
  Prom["Prometheus"] --> FE
  Prom --> AUTH
  Prom --> ACC
  Prom --> PAY
  Prom --> Exporters["node-exporter / cAdvisor"]
  Prom --> AM["Alertmanager"]
  Alloy["Alloy Docker logs"] --> Loki["Loki"]
  GRAF["Grafana"] --> Prom
  GRAF --> Loki
  GRAF --> ZBXWEB["Zabbix Web/API"]
```

A ordem real de proxies no modo HTTPS é `tls-edge:443` → `firewall:8082` → `gateway:80` → API/Frontend. O endereço `cjbank.com` é apenas mapeado no host local; não é domínio registrado. O gateway-standby não fornece troca automática.

## 2. Modos operacionais e como cada um é aplicado

| Modo | Arquivos e acionamento | Efeito |
| --- | --- | --- |
| Base HTTP | `docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build` | Firewall host 127.0.0.1:8080, alternativa 8090; sem TLS |
| HTTPS com hardening (recomendado para lab local) | `bash scripts/up-cjbank-local.sh` usa base + `infra/docker-compose.https.yml` + `infra/docker-compose.security.yml`, `--profile https` | Substitui portas 8080/8090 por TLS 127.0.0.1:443; emite/trust CA e grava `/etc/hosts` |
| HTTPS legado | `bash scripts/up-https.sh` e `HTTPS_PORT=8443` | Borda HTTPS local em 8443, se configurado |
| Backend de teste isolado | `infra/docker-compose.test.yml` | MariaDB efêmero em tmpfs e execução da suíte pytest; **nunca usar a conta de testes no banco principal** |
| Auto scaling | `--profile autoscaling` no Compose base | Habilita processo que recebe poder de administração do Docker via socket; perigoso em hosts compartilhados |
| Expo/Metro | `--profile mobile` | Servidor dev porta 8081; NFC requer development build nativo, não Expo Go |
| MITRE | `monitoring/mitre/compose.mitre.yml` (overlay opcional separado) | Receptor de alertas e correlação; **depende de segredo e rede externa específica**, não é base garantida |
| Kubernetes | `k8s/*.yaml` | Manifests de referência, imagens de registry ainda placeholder; não equivale ao ambiente Compose executado |

## 3. Matriz de TODOS os serviços do Compose base

**Critério:** serviços extraídos da chave `services` em [`infra/docker-compose.yml`](../../infra/docker-compose.yml). Portas são bindings declarados; `3000/tcp` sem `ports` não significa publicação no host.

| Serviço | Finalidade | Imagem / build | Réplicas base | Perfis | Redes | Portas host |
| --- | --- | --- | --- | --- | --- | --- |
| `firewall` | Borda HTTP, limita requisições, filtra métodos/rotas, encaminha gateway; HTTPS via 8082 interno | `nginx:1.30.6-alpine3.24-slim` | 1/indefinido | Padrão | edge_net, client_net | `${API_BIND_ADDRESS:-127.0.0.1}:8080:80; 127.0.0.1:8090:8081` |
| `gateway` | Nginx DNS Docker 127.0.0.11, rotas APIs, discovery das réplicas, redireciona frontend | `nginx:1.30.6-alpine3.24-slim` | 1/indefinido | Padrão | edge_net, bank_net | `não publicada` |
| `gateway-standby` | Gateway manual alternativo, não failover automático | `nginx:1.30.6-alpine3.24-slim` | 1/indefinido | Padrão | edge_net, bank_net | `não publicada` |
| `frontend` | Express, HTML/CSS/JS, health e métricas | `../apps/frontend` | 2 | Padrão | bank_net | `não publicada` |
| `auth-service` | FastAPI: cadastro/login, JWT/sessões, OAuth opcional, MariaDB | `context: ../apps/backend` | 2 | Padrão | bank_net, data_net | `não publicada` |
| `accounts-api` | FastAPI: contas, transações, Pix, cartões, MFA, admin, agendamentos | `context: ../apps/backend` | 2 | Padrão | bank_net, data_net | `não publicada` |
| `payments-service` | FastAPI: pagamentos, delega contas ao accounts-api por HTTP | `context: ../apps/backend` | 2 | Padrão | bank_net | `não publicada` |
| `autoscaler` | Perfil opcional; lê Prometheus e Docker socket, ajusta réplicas | `../apps/autoscaler` | 1/indefinido | ["autoscaling"] | bank_net, observability_net | `não publicada` |
| `load-generator` | Tráfego e operações fictícias, alimenta métricas/ledger | `../apps/load-generator` | 1/indefinido | Padrão | client_net | `não publicada` |
| `db` | MariaDB transacional; schema, usuário banco e monitor, volume persistente | `mariadb:11.4` | 1/indefinido | Padrão | data_net | `127.0.0.1:3307:3306` |
| `zabbix-db` | PostgreSQL exclusivo do histórico/estado do Zabbix | `postgres:16-alpine` | 1/indefinido | Padrão | zabbix_net | `não publicada` |
| `zabbix-server` | Servidor de monitoramento Zabbix | `zabbix/zabbix-server-pgsql:alpine-7.4.16` | 1/indefinido | Padrão | zabbix_net, observability_net | `não publicada` |
| `zabbix-web` | API/UI do Zabbix, fornece datasource ao Grafana | `zabbix/zabbix-web-nginx-pgsql:alpine-7.4.16` | 1/indefinido | Padrão | zabbix_net, observability_net | `127.0.0.1:8082:8080` |
| `zabbix-agent2` | Agente Zabbix com alcance MariaDB na data_net | `zabbix/zabbix-agent2:alpine-7.4.16` | 1/indefinido | Padrão | zabbix_net, data_net | `não publicada` |
| `zabbix-bootstrap` | Job de provisionamento de template, host, contas e vínculo do Grafana | `python:3.12-alpine` | 1/indefinido | Padrão | zabbix_net | `não publicada` |
| `prometheus` | Coleta métricas 15s, regras de alerta e TSDB de 15d | `prom/prometheus:v3.13.5` | 1/indefinido | Padrão | bank_net, observability_net | `127.0.0.1:9090:9090` |
| `alertmanager` | Agrupa alertas; receiver default-log e webhook MITRE declarado | `prom/alertmanager:v0.34.1` | 1/indefinido | Padrão | observability_net | `127.0.0.1:9093:9093` |
| `node-exporter` | Métricas host Linux, acesso /proc e /sys | `prom/node-exporter:v1.12.1` | 1/indefinido | Padrão | observability_net | `127.0.0.1:9100:9100` |
| `cadvisor` | Métricas Docker/containers, mounts do host | `ghcr.io/google/cadvisor:v0.60.6` | 1/indefinido | Padrão | observability_net | `127.0.0.1:18080:8080` |
| `grafana` | Dashboards e datasource Prometheus/Loki/Zabbix | `grafana/grafana:13.2.4` | 1/indefinido | Padrão | observability_net | `127.0.0.1:3001:3000` |
| `loki` | Banco de logs local, TSDB v13/retention | `grafana/loki:3.7.8` | 1/indefinido | Padrão | observability_net | `127.0.0.1:3100:3100` |
| `alloy` | Tailing arquivos Docker json-file, labels Compose, envio ao Loki | `grafana/alloy:v1.21.3` | 1/indefinido | Padrão | observability_net | `não publicada` |
| `mobile` | Perfil opcional Expo/Metro dev-server, app React Native/NFC | `context: ../apps/mobile` | 1/indefinido | ["mobile"] | — | `${MOBILE_DEV_BIND_ADDRESS:-127.0.0.1}:8081:8081` |

### Dependências, health, volumes e variáveis por serviço

| Serviço | Depende de | Volumes/mounts declarados | Variáveis passadas ao container | Healthcheck |
| --- | --- | --- | --- | --- |
| `firewall` | gateway, gateway-standby | ../apps/firewall/nginx.conf:/etc/nginx/nginx.conf:ro | — | Definido no Compose |
| `gateway` | frontend, auth-service, accounts-api, payments-service | ../apps/gateway/nginx.conf:/etc/nginx/nginx.conf:ro | — | Definido no Compose |
| `gateway-standby` | frontend, auth-service, accounts-api, payments-service | ../apps/gateway/nginx.conf:/etc/nginx/nginx.conf:ro | — | Definido no Compose |
| `frontend` | — | — | `PORT` | Definido no Compose |
| `auth-service` | db | — | `PORT`, `JWT_SECRET`, `JWT_EXPIRES_IN`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_CALLBACK_URL`, `PORTAL_BASE_URL`, `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Definido no Compose |
| `accounts-api` | db | — | `PORT`, `JWT_SECRET`, `BILLERS_ACCOUNT_NUMBER`, `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Definido no Compose |
| `payments-service` | accounts-api | — | `PORT`, `ACCOUNTS_API_URL`, `BILLERS_ACCOUNT_NUMBER` | Definido no Compose |
| `autoscaler` | prometheus | /var/run/docker.sock:/var/run/docker.sock; ../:/workspace:ro | `PROMETHEUS_URL`, `COMPOSE_PROJECT_DIR`, `POLL_INTERVAL_MS`, `SERVICES`, `SCALE_UP_RPS_PER_REPLICA`, `SCALE_DOWN_RPS_PER_REPLICA` | Não definido no Compose |
| `load-generator` | firewall | — | `GATEWAY_URL`, `REQUEST_INTERVAL_MS` | Não definido no Compose |
| `db` | — | mariadb_data:/var/lib/mysql; ../db/mariadb:/docker-entrypoint-initdb.d:ro; ../db/healthcheck.sh:/usr/local/bin/db-healthcheck.sh:ro | `MARIADB_ROOT_PASSWORD`, `MARIADB_DATABASE`, `DB_APP_PASSWORD`, `ZABBIX_MARIADB_MONITOR_PASSWORD` | Definido no Compose |
| `zabbix-db` | — | zabbix_db_data:/var/lib/postgresql/data | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Definido no Compose |
| `zabbix-server` | zabbix-db | — | `DB_SERVER_HOST`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `ZBX_CACHESIZE`, `ZBX_HISTORYCACHESIZE`, `ZBX_STARTPOLLERS`, `ZBX_STARTDBSYNCERS` | Não definido no Compose |
| `zabbix-web` | zabbix-db, zabbix-server | — | `ZBX_SERVER_HOST`, `DB_SERVER_HOST`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `ZBX_SERVER_NAME`, `PHP_TZ` | Definido no Compose |
| `zabbix-agent2` | db | — | `ZBX_SERVER_HOST`, `ZBX_HOSTNAME`, `ZBX_PASSIVE_ALLOW`, `ZBX_ACTIVE_ALLOW`, `ZBX_TIMEOUT` | Não definido no Compose |
| `zabbix-bootstrap` | zabbix-web, db, zabbix-agent2 | ../monitoring/zabbix/bootstrap.py:/bootstrap/bootstrap.py:ro; ../monitoring/zabbix/templates/template_db_mysql_agent2.yaml:/bootstrap/template.yaml:ro | `ZABBIX_API_URL`, `ZABBIX_ADMIN_PASSWORD`, `ZABBIX_GRAFANA_PASSWORD`, `ZABBIX_MARIADB_MONITOR_PASSWORD`, `MARIADB_DATABASE` | Não definido no Compose |
| `prometheus` | — | ../monitoring/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro; ../monitoring/prometheus/alert-rules.yml:/etc/prometheus/alert-rules.yml:ro; prometheus_data:/prometheus | — | Não definido no Compose |
| `alertmanager` | — | ../monitoring/alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro | — | Não definido no Compose |
| `node-exporter` | — | /proc:/host/proc:ro; /sys:/host/sys:ro; /:/rootfs:ro | — | Não definido no Compose |
| `cadvisor` | — | /:/rootfs:ro; /var/run:/var/run:ro; /sys:/sys:ro; /var/lib/docker/:/var/lib/docker:ro; /dev/disk/:/dev/disk:ro | — | Não definido no Compose |
| `grafana` | prometheus, loki, zabbix-bootstrap | ../monitoring/grafana/provisioning:/etc/grafana/provisioning:ro; grafana_data:/var/lib/grafana | `GF_SECURITY_ADMIN_USER`, `GF_SECURITY_ADMIN_PASSWORD`, `GF_USERS_ALLOW_SIGN_UP`, `GF_PLUGINS_PREINSTALL_SYNC`, `ZABBIX_GRAFANA_PASSWORD` | Não definido no Compose |
| `loki` | — | ../logging/loki/loki-config.yml:/etc/loki/loki-config.yml:ro; loki_data:/loki | — | Não definido no Compose |
| `alloy` | loki | ../logging/alloy/config.alloy:/etc/alloy/config.alloy:ro; alloy_data:/var/lib/alloy/data; ${DOCKER_CONTAINER_LOGS_DIR:-/var/lib/docker/containers}:/var/lib/docker/containers:ro | — | Não definido no Compose |
| `mobile` | firewall | ../apps/mobile:/app; mobile_node_modules:/app/node_modules | `EXPO_PUBLIC_API_URL`, `EXPO_TOKEN` | Não definido no Compose |

### Semântica de health checks

- `frontend`: `GET /health` por Node, porta 3000; `auth-service` e `accounts-api`: `GET /health` com verificação de MariaDB; `payments-service`: health HTTP do processo (não prova capacidade end-to-end do accounts-api).
- `gateway`, `gateway-standby` e `firewall`: URLs próprias `/gateway-health` e `/firewall-health`.
- `db`: script `db/healthcheck.sh` faz `SELECT 1` autenticado como `bank_app`; `zabbix-db`: `pg_isready`; `zabbix-web`: HTTP interno; `tls-edge`: `nginx -t`, que **não testa requisição TLS**, compensado pelos testes curl separados.
- `zabbix-bootstrap` é **job run-once** com `restart: no`; depender de `service_completed_successfully` para iniciar Grafana não significa que o Zabbix continuou saudável depois.

## 4. Redes Docker e isolamento

| Rede | CIDR declarado | Internal | Principais consumidores |
| --- | --- | --- | --- |
| `edge_net` | `172.30.10.0/24` | não | firewall, gateway(s), tls-edge HTTPS |
| `client_net` | `172.30.20.0/24` | sim | firewall, load-generator, tls-edge HTTPS |
| `bank_net` | `172.30.30.0/24` | não | gateway(s), frontend, APIs, prometheus, autoscaler |
| `data_net` | `172.30.50.0/24` | sim | MariaDB, auth, accounts, Zabbix Agent |
| `observability_net` | `172.30.40.0/24` | não | Prometheus, Grafana, Loki, Zabbix, Alloy, exporters |
| `zabbix_net` | `172.30.60.0/24` | sim | Zabbix web/server/agent/bootstrap, PostgreSQL Zabbix |

`Docker Embedded DNS` em `127.0.0.11` é usado pelo gateway com cache `valid=10s` para descobrir réplicas. O Compose define CIDRs fixos na `main`; instalações que modifiquem os ranges devem preservar isolamento e testar possíveis `overlap`. Endereços IP de containers são dinâmicos. `internal: true` é isolamento da rede Docker; não é, por si só, prova de segmentação de um cluster remoto.

## 5. Portas, usuários e volumes persistentes

| Entrada | Porta local | Serviço interno | Escopo |
| --- | --- | --- | --- |
| CJ Bank TLS local | 127.0.0.1:443 (modo HTTPS) | tls-edge:443 → firewall:8082 | Apenas host com entrada DNS local |
| CJ Bank base HTTP | 127.0.0.1:8080/8090 (modo sem overlay) | firewall:80/8081 | HTTP base, não deve ficar publicado com overlay HTTPS |
| Grafana | 127.0.0.1:3001 | grafana:3000 | Painéis |
| Prometheus | 127.0.0.1:9090 | prometheus:9090 | Métricas |
| Alertmanager | 127.0.0.1:9093 | alertmanager:9093 | Alertas |
| Zabbix Web | 127.0.0.1:8082 | zabbix-web:8080 | API e interface Zabbix |
| Loki | 127.0.0.1:3100 | loki:3100 | Logs |
| Node Exporter | 127.0.0.1:9100 | node-exporter:9100 | Host |
| cAdvisor | 127.0.0.1:18080 | cadvisor:8080 | Containers |
| MariaDB debug | 127.0.0.1:3307 | db:3306 | Depuração local |
| Mobile Metro | 127.0.0.1:8081 (perfil mobile, variável) | mobile:8081 | Dev server |
| MITRE Receiver | 127.0.0.1:8097 (overlay opcional) | mitre-receiver:8000 | Webhook local |

Volumes nomeados: `mariadb_data`, `zabbix_db_data`, `prometheus_data`, `grafana_data`, `loki_data`, `alloy_data`, `mobile_node_modules`. Arquivos bind-mount em leitura como as configs Nginx, Prometheus, Grafana, Alloy, templates Zabbix e scripts SQL; o socket `/var/run/docker.sock` do autoscaler tem privilégio de administração sobre o daemon. **Não execute `docker compose down -v` na stack real.** O banco transacional é único, sem HA de dados/failover automático.

## 6. Variáveis do infra/.env.example (não são segredos reais)

| Variável | Default/exemplo **não sensível** | Uso/configuração |
| --- | --- | --- |
| `COMPOSE_PROJECT_NAME` | `cj-project` | **não referenciada no Compose base; verificar código/overlay** |
| `MARIADB_ROOT_PASSWORD` | **valor privado; não documentar** | `db` |
| `MARIADB_DATABASE` | `banco_aurora` | `auth-service`, `accounts-api`, `db`, `zabbix-bootstrap` |
| `DB_APP_PASSWORD` | **valor privado; não documentar** | `auth-service`, `accounts-api`, `db` |
| `JWT_SECRET` | **valor privado; não documentar** | `auth-service`, `accounts-api` |
| `GRAFANA_ADMIN_USER` | `admin` | `grafana` |
| `GRAFANA_ADMIN_PASSWORD` | **valor privado; não documentar** | `grafana` |
| `ZABBIX_DB_PASSWORD` | **valor privado; não documentar** | `zabbix-db`, `zabbix-server`, `zabbix-web` |
| `ZABBIX_ADMIN_PASSWORD` | **valor privado; não documentar** | `zabbix-bootstrap` |
| `ZABBIX_GRAFANA_PASSWORD` | **valor privado; não documentar** | `zabbix-bootstrap`, `grafana` |
| `ZABBIX_MARIADB_MONITOR_PASSWORD` | **valor privado; não documentar** | `db`, `zabbix-bootstrap` |
| `EXPO_PUBLIC_API_URL` | `https://192.168.1.100:8443` | `mobile` |
| `API_BIND_ADDRESS` | `127.0.0.1` | `firewall` |
| `MOBILE_DEV_BIND_ADDRESS` | `127.0.0.1` | `mobile` |
| `EXPO_TOKEN` | **valor privado; não documentar** | `mobile` |
| `GOOGLE_CLIENT_ID` | `(vazio)` | `auth-service` |
| `GOOGLE_CLIENT_SECRET` | **valor privado; não documentar** | `auth-service` |
| `GOOGLE_CALLBACK_URL` | `https://localhost:8443/api/auth/google/callback` | `auth-service` |
| `PORTAL_BASE_URL` | `https://localhost:8443` | `auth-service` |
| `MFA_ENCRYPTION_KEY` | **valor privado; não documentar** | **não referenciada no Compose base; verificar código/overlay** |
| `SMS_PROVIDER_URL` | `(vazio)` | **não referenciada no Compose base; verificar código/overlay** |
| `SMS_PROVIDER_TOKEN` | **valor privado; não documentar** | **não referenciada no Compose base; verificar código/overlay** |
| `HTTPS_BIND_ADDRESS` | `127.0.0.1` | **não referenciada no Compose base; verificar código/overlay** |
| `HTTPS_PORT` | `8443` | **não referenciada no Compose base; verificar código/overlay** |

**Variáveis de código sem encaminhamento explícito no Compose base:** o módulo `apps/backend/accounts-api/accounts_api/banking_extras.py` consulta `SMS_PROVIDER_URL` e `SMS_PROVIDER_TOKEN`, mas `accounts-api.environment` no Compose base **não as passa**; definir somente em `infra/.env` não as torna visíveis no container. `MFA_ENCRYPTION_KEY` também é consultada em `accounts_api/main.py`, mas não é injetada pelo Compose base, provocando fallback para `JWT_SECRET` quando ausente. São diferenças documentais/operacionais a corrigir ou aceitar explicitamente. `GOOGLE_*` é opcional e ausência desabilita OAuth.

**Variáveis operacionais adicionais fixadas no Compose base:** `PORT`, `JWT_EXPIRES_IN=1h`, `DB_HOST=db`, `DB_PORT=3306`, `DB_USER=bank_app`, `ACCOUNTS_API_URL=http://accounts-api:3000`, `BILLERS_ACCOUNT_NUMBER=BILLERS-0`, `PROMETHEUS_URL`, `COMPOSE_PROJECT_DIR`, `POLL_INTERVAL_MS=20000`, `SERVICES`, `SCALE_UP_RPS_PER_REPLICA=5`, `SCALE_DOWN_RPS_PER_REPLICA=1`, `GATEWAY_URL=http://firewall`, `REQUEST_INTERVAL_MS=1000`, `PHP_TZ=America/Sao_Paulo`, `ZBX_CACHESIZE=32M`, `ZBX_HISTORYCACHESIZE=16M`, `ZBX_STARTPOLLERS=5`, `ZBX_STARTDBSYNCERS=2`, `GF_PLUGINS_PREINSTALL_SYNC=alexanderzobnin-zabbix-app@6.10.1`.

## 7. Segurança e hardening do overlay

Fonte: [`infra/docker-compose.security.yml`](../../infra/docker-compose.security.yml) e [`infra/docker-compose.https.yml`](../../infra/docker-compose.https.yml).

| Serviço | CPU limit (Compose) | Memória limite | Hardening relevante |
| --- | --- | --- | --- |
| `firewall` | `1` | `512m` | FS read-only, no-new-privileges, tmpfs |
| `gateway` | `1` | `512m` | FS read-only, no-new-privileges, tmpfs |
| `gateway-standby` | `1` | `512m` | FS read-only, no-new-privileges, tmpfs |
| `frontend` | `1` | `512m` | FS read-only, drop ALL, no-new-privileges, tmpfs |
| `auth-service` | `1` | `512m` | FS read-only, drop ALL, no-new-privileges, tmpfs |
| `accounts-api` | `1` | `768m` | FS read-only, drop ALL, no-new-privileges, tmpfs |
| `payments-service` | `1` | `512m` | FS read-only, drop ALL, no-new-privileges, tmpfs |
| `autoscaler` | `1` | `512m` | no-new-privileges |
| `load-generator` | `1` | `512m` | FS read-only, drop ALL, no-new-privileges, tmpfs |
| `db` | `2` | `2g` | no-new-privileges |
| `zabbix-db` | `2` | `1g` | no-new-privileges |
| `zabbix-server` | `2` | `1g` | no-new-privileges |
| `zabbix-web` | `1` | `1g` | no-new-privileges |
| `zabbix-agent2` | `1` | `512m` | no-new-privileges |
| `zabbix-bootstrap` | `1` | `256m` | FS read-only, drop ALL, no-new-privileges, tmpfs |
| `prometheus` | `2` | `1g` | FS read-only, drop ALL, no-new-privileges, tmpfs |
| `alertmanager` | `1` | `512m` | no-new-privileges |
| `node-exporter` | `1` | `512m` | FS read-only, drop ALL, no-new-privileges, tmpfs |
| `cadvisor` | `1` | `512m` | no-new-privileges |
| `grafana` | `2` | `1g` | FS read-only, drop ALL, no-new-privileges, tmpfs |
| `loki` | `1` | `1g` | FS read-only, drop ALL, no-new-privileges, tmpfs |
| `alloy` | `1` | `512m` | FS read-only, drop ALL, no-new-privileges, tmpfs, user "0:473" |
| `mobile` | `2` | `2g` | no-new-privileges |

A rotação de logs Docker usa driver `json-file`, `max-size=10m`, `max-file=3`, compressão habilitada e labels Compose para seleção pelo Alloy. O Nginx na borda filtra métodos e limita tamanho de body a **100 KiB**; o HTTP interno não é mTLS. O certificado de desenvolvimento é emitido pelo script, confiado apenas nos perfis/sistema do próprio host; `cjbank.com` não é público. Nunca comitar chaves `infra/.local-ca` nem credenciais.

## 8. Roteamento HTTP/API e frontend

| Entrada no gateway | Origem interna | Destino |
| --- | --- | --- |
| `/api/auth/*` | proxy gateway | `auth-service:3000/*` |
| `/api/accounts/*` | proxy gateway | `accounts-api:3000/*` |
| `/api/pix/*` | proxy gateway | `accounts-api:3000/pix/*` |
| `/api/payments/*` | proxy gateway | `payments-service:3000/*` |
| `/*` restante | proxy gateway | `frontend:3000` Express estático |

Fonte: [`apps/gateway/nginx.conf`](../../apps/gateway/nginx.conf). O firewall mascara certos identificadores em logs e nega rotas de métricas/documentação públicas. Páginas: `index.html`, `login.html`, `cadastro.html`, `dashboard.html`, `conta.html`, `transferencias.html`, `pagamentos.html`, `pix.html`, `perfil.html`, `admin.html`. Cada uma tem JS/CSS correspondente em `apps/frontend/public/assets`. A landing usa `motion.js` + `motion.css`: `IntersectionObserver`, progresso de rolagem, parallax de baixa amplitude e respeito a `prefers-reduced-motion`. Sem biblioteca de animação externa.

## 9. Dados transacionais, segurança de conta e rotinas

Banco MariaDB é iniciado pelo [`001_schema.sql`](../../db/mariadb/001_schema.sql), criação de `bank_app` em [`002_app_role.sh`](../../db/mariadb/002_app_role.sh), `zbx_monitor` em [`003_zabbix_monitor.sh`](../../db/mariadb/003_zabbix_monitor.sh) e tabelas gerenciais em [`004_staff_admin.sql`](../../db/mariadb/004_staff_admin.sql). Os scripts em `docker-entrypoint-initdb.d` rodam **somente com volume novo**, não são migrações executadas automaticamente em bases já persistidas.

Tabelas transacionais identificadas: `customers`, `users`, `accounts`, `transactions`, `pix_keys`, `payment_cards`, `account_preferences`, `account_security_settings`, `auth_sessions`, `auth_access_events`, `phone_verification_challenges`, `scheduled_transfers`; administrativas: `staff_roles`, `admin_stepups`, `admin_cases`, `admin_audit_events`. As APIs executam auth/JWT, senha bcrypt, dados de saldo em centavos, ledger idempotente, chaves Pix locais, cartões virtuais, MFA TOTP, sessão e rastreabilidade; o worker `scheduled_transfer_worker` é iniciado dentro das réplicas `accounts-api`.

**Atenção:** o worker de transferências agendadas roda nas réplicas do accounts-api; operações concorrentes devem ser avaliadas no banco e nos testes (não presumir execução única sem verificar transações/locks). `load-generator` produz operações de demonstração no ledger; não se deve confundir com teste inofensivo em dados reais. `apps/portal` continua no Git, mas não é serviço da stack base.

## 10. Observabilidade aplicada: métricas, logs e dashboards

- **Prometheus**: [`prometheus.yml`](../../monitoring/prometheus/prometheus.yml) com `scrape_interval=15s`, `evaluation_interval=15s`, jobs `prometheus`, `node-exporter`, `cadvisor`, `frontend`, `auth-service`, `accounts-api`, `payments-service`; retenção do TSDB `15d` no comando do Compose. Os backends publicam `bank_http_requests_total` e histograma `bank_http_request_duration_seconds`; contadores de logins e transferências alimentam alertas/paineis. **Nenhum exporter Nginx/gateway está configurado**. Alvos estáticos por nome DNS não são prova de coleta individual de todas as réplicas.
- **Alertas**: [`alert-rules.yml`](../../monitoring/prometheus/alert-rules.yml): disponibilidade de serviços/host, erros HTTP, latência P95, falhas de transferências, tentativas de login malsucedidas, CPU de container. [`alertmanager.yml`](../../monitoring/alertmanager/alertmanager.yml) agrupa por `alertname/severity`, espera 10s, intervalo 30s, repete 1h; `default-log` não tem destino externo e o webhook `mitre-correlator` exige receptor opcional e arquivo de token, ausentes do Compose base.
- **Grafana**: imagem `13.2.4`, plugin `alexanderzobnin-zabbix-app@6.10.1`; datasource Prometheus `prometheus:9090` padrão, Loki `loki:3100`, Zabbix `zabbix-web:8080/api_jsonrpc.php` com usuário somente leitura `grafana_reader` e senha do ambiente. Diretório de dashboards é montado read-only e reavaliado a cada `30s`; arquivos `overview.json`, `disponibilidade-servicos.json`, `transacoes-bancarias.json`. **Os dois últimos são JSON no formato resource `dashboard.grafana.app/v2`; importabilidade deve ser confirmada no Grafana e na suíte de provisioning**, não apenas pela presença do arquivo.
- **Zabbix**: server, web e Agent 2 em `7.4.16`, PostgreSQL `16` dedicado; bootstrap importa template MySQL Agent 2, cria host `bank-db-mariadb`, usuário `grafana_reader`; agente acessa MariaDB por `data_net`. O template de PostgreSQL existe no repositório, mas não é automaticamente instalado pelo bootstrap descrito.
- **Alloy**: `1.21.3`, faz tail de `/var/lib/docker/containers/*/*-json.log`, parseia `attrs` e labels Compose; keep somente logs com `compose_project`, envia para `loki:3100/loki/api/v1/push`. O host pode definir `DOCKER_CONTAINER_LOGS_DIR`; se driver Docker não for `json-file` ou caminhos divergirem, a ingestão precisa de ajuste.
- **Loki**: `3.7.8`, backend filesystem, schema TSDB `v13`, retenção configurada `168h` (7 dias), compactor com retenção habilitada; `auth_enabled=false` é aceitável somente em rede restrita/laboratório.

## 11. Mobile, MITRE, Kubernetes e componentes opcionais

- **Mobile Expo**: [`apps/mobile/app.json`](../../apps/mobile/app.json) versão app `0.1.0`, plataformas Android/iOS/Web, nova arquitetura habilitada e `react-native-nfc-manager`; `EXPO_PUBLIC_API_URL` validada para HTTPS por `api-endpoint.js`; plugin `withCjNetworkSecurity.js` proíbe cleartext da API na release Android, com regras específicas para debug. NFC requer build nativo e hardware/testes reais não são comprovados pelo Compose.
- **MITRE Enterprise ATT&CK**: dataset STIX 2.1 versão `19.2`, mapeamento em `alert-technique-mapping.yml`, receptor Python FastAPI que autentica Bearer e salva JSONL em `monitoring/mitre/output/events.jsonl`. É correlação **hipotética/provisional**, não prova ataque. O Compose opcional exige `monitoring/mitre/.env`, token do Alertmanager e rede externa com nome concreto; **não é plug-and-play**.
- **Kubernetes**: namespace `banco-aurora`; MariaDB StatefulSet com PVC `2Gi`, três Deployments backend com HPA CPU 70%, frontend Deployment/HPA e dois Ingress Nginx (Pix separado). Arquivos `SEU_REGISTRY/...:latest` são placeholders; `db-init-scripts` referenciado como ConfigMap deve existir no cluster, mas não é criado por `k8s/03-mariadb.yaml`. Não atribuir alta disponibilidade nem produção a esses manifests.

## 12. Comandos de validação e coleta de evidências (sem exibir segredos)

```bash
cd ~/Projects/CJ-PROJECT
git status -sb
docker compose version
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml config --quiet
bash scripts/test-cjbank-local.sh
bash scripts/validate-cjbank-total.sh
# Opcional: testes de backend em banco temporário
CJ_DEEP=1 bash scripts/validate-cjbank-total.sh
```

`config --quiet` valida a sintaxe sem imprimir segredos interpolados; evite compartilhar `docker compose config` ou `docker inspect` integrais porque incluem informações confidenciais. Valide serviços por `docker compose ps`, saúde por `curl` e logs, TLS sem `-k`, métricas em `/api/v1/targets`, datasources e dashboards via API. A suíte `scripts/validate-e2e.sh` possui fluxos que escrevem registros de teste: use somente no laboratório; no modo HTTPS ajuste a `BASE_URL` para `https://cjbank.com` após revisar as premissas do script. Não executar destruição ou limpeza de volumes.

## 13. Pendências e diferenças importantes entre existência e funcionamento

| Situação | Evidência no código | Estado comprovável apenas por execução |
| --- | --- | --- |
| HTTPS local | Scripts, CA, `tls-edge`, overlay, firewall:8082 | No novo computador ainda deve ser validado pelo instalador/teste |
| Monitoramento Zabbix | Template MySQL e bootstrap | Conferir importação, triggers e painel real |
| Grafana dashboards v2 | Arquivos versionados em `json/` | Verificar importação completa e consultas sem erro |
| Webhook MITRE | URL no Alertmanager, overlay separado | Receptor e segredo ausentes no Compose base; integração depende do overlay |
| SMS e MFA key externa | `env.example` e leitura `os.getenv` | Valores não repassados ao container accounts-api no Compose base |
| Kubernetes | Arquivos de referência com placeholders | Não testado/aplicado como implantação de produção |
| HA | Réplicas em apps e gateway alternativo | DB é instância única; failover do gateway é manual |
| Exposição pública | Config local loopback e CA privada | Não há DNS/certificado público provisionados |

**Consulta complementar**: [Inventário de todos os arquivos versionados](../INVENTARIO_ARQUIVOS_MAIN.md), [Versões e dependências npm/Python/Docker](../VERSOES_DEPENDENCIAS_MAIN.md), [Documentação principal](../README.md), [HTTPS/local](../HTTPS_LOCAL_CJBANK.md), [Matriz de validação](../VALIDATION_MATRIX.md), [Contratos](../aplicacao/contratos-de-servicos.md), [Projeto de monitoramento](../observabilidade/arquitetura.md), [Runbook](../operacao/manual-operacional.md).
