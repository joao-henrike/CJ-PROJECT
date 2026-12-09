# Infra — Docker Compose, redes, volumes, segurança e HTTPS

> **Fonte de verdade de implantação:** [`docker-compose.yml`](docker-compose.yml), [`docker-compose.https.yml`](docker-compose.https.yml), [`docker-compose.security.yml`](docker-compose.security.yml), [`docker-compose.test.yml`](docker-compose.test.yml), [`.env.example`](.env.example). Documentação de instalação: [guia passo a passo](../docs/INSTALL_HTTPS_NEW_PC.md).

## 1. Arquivos e precedência

| Arquivo | Papel |
| --- | --- |
| `docker-compose.yml` | Serviços base (23), redes, volumes, healthchecks, profiles |
| `docker-compose.https.yml` | `tls-edge`, porta `443`, certificados da CA local e `ports: !override []` do firewall |
| `docker-compose.security.yml` | CPU/memória/PIDs, `no-new-privileges`, FS read-only, tmpfs e rotação JSON |
| `docker-compose.test.yml` | Teste isolado Python/MariaDB; não usar como produção |
| `.env.example` | Modelo completo sem senhas, URLs e defaults |
| `.env` (local) | Segredos e configurações reais, `chmod 600`, ignorado pelo Git |
| `.local-ca/` (local) | CA e certificados privados do laboratório, nunca versionar |

**Ordem do Compose importa:** base → HTTPS → security. Para a diretiva `!override`, exige **Docker Compose 2.24+**.

## 2. Comandos do modo HTTPS (não destrutivos)

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
# Não seguir sem infra/.env pronto: o instalador não o cria.
test -s infra/.env || exit 1
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml config --quiet

# Entrada recomendada, como usuário normal:
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh

sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml ps
```

Para reiniciar mantendo dados, reutilize o instalador ou os mesmos overlays; não misture Compose base HTTP com HTTPS sobre o mesmo projeto. Para rebuild só do frontend, consulte [runbook de deploy](../docs/runbooks/DEPLOY_ATUALIZACAO.md).

## 3. Redes Docker (CIDRs declarados)

| Rede | Sub-rede | Isolamento | Uso |
| --- | --- | --- | --- |
| `edge_net` | `172.30.10.0/24` | bridge | Gateway/firewall/TLS |
| `client_net` | `172.30.20.0/24` | `internal: true` | Gerador de carga/firewall/TLS |
| `bank_net` | `172.30.30.0/24` | bridge | Frontend/APIs/Prometheus |
| `observability_net` | `172.30.40.0/24` | bridge | Métricas, logs, dashboards, Zabbix |
| `data_net` | `172.30.50.0/24` | `internal: true` | MariaDB, auth/accounts, Zabbix Agent 2 |
| `zabbix_net` | `172.30.60.0/24` | `internal: true` | PostgreSQL/Zabbix |

IPs de containers são **dinâmicos**, serviço se resolve pelo nome DNS do Compose; CIDR fixo pode conflitar com redes já presentes no computador. Não ajuste ranges às cegas nem apague redes de outros projetos.

## 4. Persistência e portas

Volumes nomeados: `mariadb_data`, `zabbix_db_data`, `prometheus_data`, `grafana_data`, `loki_data`, `alloy_data`, `mobile_node_modules`. Remover/recriar containers **não equivale** a remover volumes. Nunca usar `down -v` em dados importantes.

| Host local | Serviço | Rede/considerações |
| --- | --- | --- |
| `127.0.0.1:443` | TLS-edge `443` | `cjbank.com` em `/etc/hosts`, CA privada |
| `127.0.0.1:3001` | Grafana `3000` | Acesso administrativo |
| `127.0.0.1:9090` | Prometheus `9090` | API de métricas e lifecycle |
| `127.0.0.1:9093` | Alertmanager `9093` | Alertas |
| `127.0.0.1:3100` | Loki `3100` | Sem auth |
| `127.0.0.1:8082` | Zabbix Web `8080` | UI/APIs |
| `127.0.0.1:3307` | MariaDB `3306` | Diagnóstico local |
| `127.0.0.1:18080` | cAdvisor `8080` | Containers |
| `127.0.0.1:9100` | Node Exporter `9100` | Host |
| `127.0.0.1:5602` | Wazuh Dashboard `5601` | SIEM opcional (`--profile siem`) |
| `127.0.0.1:1514` | Wazuh Agent `1514/TCP` | Comunicação local do agente |
| `127.0.0.1:1515` | Wazuh enrollment `1515/TCP` | Enrollment local do agente |

No modo HTTPS o firewall deixa de expor 8080/8090; internamente `tls-edge:443 → firewall:8082 → gateway:80`.

## 5. Variáveis e segredos

O procedimento seguro é copiar **integralmente** `.env.example` para `.env`, depois gerar os segredos `MARIADB_ROOT_PASSWORD`, `DB_APP_PASSWORD`, `JWT_SECRET`, `GRAFANA_ADMIN_PASSWORD`, `ZABBIX_DB_PASSWORD`, `ZABBIX_ADMIN_PASSWORD`, `ZABBIX_GRAFANA_PASSWORD`, `ZABBIX_MARIADB_MONITOR_PASSWORD`, `MFA_ENCRYPTION_KEY` com valores independentes. Não regenere senhas se os volumes já existem. O instalador HTTPS atualiza somente URLs/portas e cria um backup restrito.

**Limites conhecidos:** o Compose base ainda não injeta `SMS_PROVIDER_URL`/`SMS_PROVIDER_TOKEN` nem `MFA_ENCRYPTION_KEY` no `accounts-api`. A chave MFA deriva de `JWT_SECRET` enquanto não injetada. Google OAuth depende de credenciais e callback no provedor.

## 6. Configurações e controle de versões

O catálogo completo com todas as 23 entradas, versões, porta/rede/env/volume e hardening fica em [Mapa de componentes](../docs/MAPA_COMPONENTES_CONFIGURACOES_MAIN.md); imagens e packages em [Versões](../docs/VERSOES_DEPENDENCIAS_MAIN.md). O `infra/docker-compose.yml` usa tags Docker nem todas pinadas por digest; não alegue reprodutibilidade byte a byte sem `docker image inspect`.

## 7. Segurança e recuperação

Nunca tornar `infra/.env` público, abrir o TLS de laboratório na Internet ou montar o socket Docker sem necessidade. Logs e arquivos de backup exigem controle de acesso. Ao ocorrer falha, preserve containers/volumes, capture logs e consulte [runbooks](../docs/runbooks/README.md) e [playbooks](../docs/playbooks/README.md).

## 8. SIEM opcional (Wazuh)

O Wazuh fica em docker-compose.siem.yml, isolado na rede observability_net e habilitado somente com o perfil siem. Consulte o guia em ../docs/observabilidade/siem-wazuh.md. O bootstrap gera certificados e segredos locais; nunca versione infra/siem/.env, hashes internos ou certificados privados.

### Ativar o SIEM

Depois de preparar o ambiente, execute `bash scripts/bootstrap-siem.sh` e `bash scripts/up-siem.sh`. Para detalhes de requisitos, coleta e validação, consulte `docs/observabilidade/siem-wazuh.md`. Não use `docker compose down -v`: o Indexer guarda eventos em volume persistente.
