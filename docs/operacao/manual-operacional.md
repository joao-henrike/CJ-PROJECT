# CJ Bank — runbook de operação, diagnóstico e recuperação

> **Ambiente:** host Linux com Docker Engine e plugin Compose. O arquivo de orquestração principal fica em `infra/docker-compose.yml`. Estes comandos referem-se a laboratório e **não** destroem volumes por padrão.

> **Passo a passo completo e histórico de comandos:** [instalação, inicialização e testes](../INSTALLATION_AND_TEST_HISTORY.md). O documento abaixo permanece como referência de operação/recuperação.

## Pré-requisitos e segredos

1. Clone o repositório, entre na raiz e confirme o Docker (`docker version`, `docker compose version`).
2. `cp -n infra/.env.example infra/.env`; edite `infra/.env`, criando **segredos distintos** para root MariaDB, usuário `bank_app`, JWT, Grafana e Zabbix. Use `openssl rand -hex 32` para chaves indicadas como hexadecimais.
3. Mantenha `API_BIND_ADDRESS=127.0.0.1` e `MOBILE_DEV_BIND_ADDRESS=127.0.0.1` no ambiente local; não versione o `.env`.
4. Verifique conflitos das redes `172.30.10.0/24` até `172.30.60.0/24` com VPNs, interfaces e redes Docker existentes.

## Inicialização recomendada: CJ Bank local com HTTPS (14/11/2026)

Para o ambiente web confirmado no Debian, rode **sem sudo na chamada principal**:

```bash
cd ~/Projects/CJ-PROJECT
git status -sb
git pull --ff-only origin main
bash scripts/up-cjbank-local.sh
```

O script mantém volumes MariaDB/Zabbix/Grafana, reutiliza a CA existente, prepara a confiança Debian/Firefox, atualiza `/etc/hosts` **somente no host** para `cjbank.com → 127.0.0.1`, define `HTTPS_PORT=443` e valida as páginas/APIs sem `-k`. Depois, navegue para `https://cjbank.com`. Não confundir com um domínio público ou com endpoint acessível pelo celular.

**Diagnóstico rápido e não destrutivo:**

```bash
getent ahostsv4 cjbank.com | head
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt \
  -verify_hostname cjbank.com infra/.local-ca/server.crt
curl --noproxy '*' -I https://cjbank.com
curl --noproxy '*' -fsS https://cjbank.com/api/auth/health
```

Esperado: `127.0.0.1`, `OK`, HTTP 200 e payload de health. Consulte [HTTPS local: validações, renovação e troubleshooting](../HTTPS_LOCAL_CJBANK.md) para todos os endpoints, verificação de SAN e logs.

**Sintomas históricos:** `SEC_ERROR_UNKNOWN_ISSUER` (CA não confiada no Firefox), `curl (60) unable to get local issuer` (bundle Debian antigo), `Hostname cjbank.com does NOT match certificate` (leaf sem SAN). Foram corrigidos nos scripts `trust-dev-ca.sh`, `up-https.sh`, `dev-ca.sh` e `up-cjbank-local.sh`; não resolva desligando verificação TLS.

**Bootstrap Zabbix:** o host do operador completou `zabbix-bootstrap` depois de retirar `interfaces` somente do payload `host.update`. **A versão atual de `monitoring/zabbix/bootstrap.py` na main ainda contém esse campo**; antes de declarar nova instalação idempotente, é necessário reconciliar a correção local no GitHub. Se falhar, preserve volumes e capture `logs --tail=150 zabbix-bootstrap`.

## Correção: Internal Server Error na página inicial por permissão (16/11/2026)

**Diagnóstico confirmado em um Kali local:** `/tls-health`, `/login.html` e `/api/*/health` retornavam HTTP 200, mas `/` devolvia HTTP 500. O `docker compose ps` mostrava `frontend` como `healthy`, embora seus logs incluíssem:

```text
Error: EACCES: permission denied, open '/app/public/index.html'
```

**Causa imediata:** Express executa com o usuário `node`, sem permissão de leitura no arquivo estático copiado para a imagem. Uma possível origem é executar `git pull`/checkout com `umask 077` ainda ativo após gerar `infra/.env`, fazendo o arquivo do host ser criado com permissão `600`. O modo do arquivo no host não foi medido nessa ocorrência; portanto esta origem é **hipótese**, diferentemente do EACCES observado.

**Correção definitiva no código:** [`apps/frontend/Dockerfile`](../../apps/frontend/Dockerfile) agora executa `RUN chmod -R a+rX /app/public` **antes** de `USER node`. Isso concede leitura dos arquivos públicos e travessia dos diretórios estáticos sem mudar a propriedade/segredos do `.env` e sem executar o frontend como root.

**Aplicar no Kali já instalado:** faça pull e **rebuild somente do frontend**, com os mesmos três arquivos Compose do HTTPS:

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
git status -sb
git pull --ff-only origin main || exit 1
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml \
  up -d --build --no-deps frontend

curl --noproxy '*' --fail --show-error \
  -o /dev/null -w 'Landing HTTP %{http_code}\n' \
  https://cjbank.com/

bash scripts/test-cjbank-local.sh
```

Depois pressione Ctrl+Shift+R no Firefox. **Não** remova volumes, regenere senhas, desative segurança ou use `chmod -R 777`. O resultado após reconstrução depende da execução no host: se ainda falhar, confira `docker compose logs --tail=80 frontend` no mesmo perfil HTTPS.

## Atualização seletiva do frontend — modo HTTPS (16/11/2026)

Se a mudança na `main` for **somente visual**, como a remoção da faixa de aviso superior de `apps/frontend/public/index.html`, não é necessário reiniciar banco, APIs, Grafana ou Zabbix.

```bash
# Execute dentro da main e confira alterações locais antes do pull:
cd "$(git rev-parse --show-toplevel)" || exit 1
git status -sb
git pull --ff-only origin main || exit 1

sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml \
  up -d --build --no-deps frontend

bash scripts/test-cjbank-local.sh
```

Recarregue `https://cjbank.com` no Firefox com **Ctrl+Shift+R**. A imagem do frontend usa `COPY public ./public` no Dockerfile, logo mudanças no HTML/CSS/JS exigem rebuild. Caso o `git pull` também modifique APIs, Nginx, redes, overlays, certificados ou migrations, prefira `bash scripts/up-cjbank-local.sh` e testes completos, **preservando volumes e segredos**. Para primeira instalação, siga [guia novo PC](../INSTALL_HTTPS_NEW_PC.md) para criar `infra/.env` com todos os segredos antes de subir.

## Inicialização idempotente (modo HTTP base, histórico)

Execute **da raiz** do repositório:

```bash
docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build
docker compose --env-file infra/.env -f infra/docker-compose.yml ps
```

`--build` constrói as imagens locais; `depends_on: service_healthy` aguarda os componentes contemplados pelas dependências de saúde, mas não prova funcionalidade E2E. Use `docker compose ... logs --tail=100 <serviço>` para investigar erros. Não use `down -v` no banco de demonstração.

## Verificações rápidas — modo base HTTP sem overlay

Os comandos abaixo `http://127.0.0.1:8080` referem-se **somente ao Compose base**. O overlay HTTPS despublica 8080/8090 do host. Para os testes atuais de `cjbank.com`, utilize os comandos da seção anterior ou [o guia HTTPS](../HTTPS_LOCAL_CJBANK.md).

```bash
curl -fsS http://127.0.0.1:8080/firewall-health
curl -fsS http://127.0.0.1:8080/api/auth/health
curl -fsS http://127.0.0.1:8080/api/accounts/health
curl -fsS http://127.0.0.1:8080/api/payments/health
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:3100/ready
docker compose --env-file infra/.env -f infra/docker-compose.yml ps
```

Interfaces **no modo HTTP base**: portal `:8080`, standby manual `:8090`, Zabbix `:8082`, Grafana `:3001`, Prometheus `:9090`, Alertmanager `:9093`, Loki `:3100`, cAdvisor `:18080`, node-exporter `:9100`, MariaDB `:3307`.

## Diagnóstico orientado a sintomas

| Sintoma | Inspecionar | Cuidado |
| --- | --- | --- |
| Portal HTTPS indisponível | resolução `cjbank.com` em `/etc/hosts`, CA, `tls-edge`, porta `127.0.0.1:443`, firewall, gateway, frontend | `/tls-health` não comprova API/login; não use `-k` |
| Portal HTTP base indisponível | `firewall`, `gateway`, `frontend`, DNS e 8080 | endpoint não publicado quando overlay HTTPS ativo |
| API 502/503 | `gateway` + serviço alvo + `db`; `docker compose ps` | Não reiniciar banco antes de salvar logs |
| Login falha | auth-service, MariaDB, JWT_SECRET, sessões, OAuth opcional | Não exibir JWT/segredos no log compartilhado |
| Transferência rejeitada | accounts-api, status/reserva de saldo, idempotência, MFA | Não fazer retry com nova chave de idempotência sem investigar |
| Zabbix não vê MariaDB | zabbix-agent2 ↔ db na `data_net`, zabbix-server na `zabbix_net` | Zabbix DB PostgreSQL não é banco do aplicativo |
| Grafana vazio | Prometheus/Loki/Zabbix datasources; targets Prometheus | Um target DNS não prova coleta de cada réplica |
| Worker agendado suspeito | logs `accounts-api` de todas as réplicas + `scheduled_transfers` | Testar concorrência antes de escalar |
| Autoscaling não funciona | perfil `autoscaling`, Docker socket, métricas `bank_http_requests_total` | Socket equivale a permissão elevada no host |

## Parada e reinício

Para reiniciar preservando dados **e mantendo o mesmo modo HTTPS**, execute `bash scripts/up-cjbank-local.sh` (também verifica SAN e eventual vencimento). Para apenas inspecionar a stack atual, use o comando completo de `docker compose --profile https --env-file infra/.env -f infra/docker-compose.yml -f infra/docker-compose.https.yml -f infra/docker-compose.security.yml ps`. Os exemplos abaixo omitem overlays e ilustram o **modo HTTP base**; não os use como substitutos diretos ao start HTTPS.

```bash
docker compose --env-file infra/.env -f infra/docker-compose.yml stop
docker compose --env-file infra/.env -f infra/docker-compose.yml start
# Para derrubar containers e redes mantendo volumes:
docker compose --env-file infra/.env -f infra/docker-compose.yml down
```

`down` sem `-v` mantém volumes nomeados. Nunca execute `down -v` sem autorização específica, backup verificado e pleno entendimento da perda de dados.

## Migração de schema existente

`scripts/migrate-db.sh` reaplica `001_schema.sql`, `002_app_role.sh` e `003_zabbix_monitor.sh`, verificando `bank_app`. Os scripts `docker-entrypoint-initdb.d` só executam automaticamente **na primeira criação de volume**. `CREATE TABLE IF NOT EXISTS` não altera colunas existentes; a rotina **não converte** PostgreSQL em MariaDB e não substitui migração versionada.

## Backup de dados de laboratório

Antes de qualquer alteração de schema, faça backup do MariaDB e valide a restauração **em um ambiente isolado**. Exemplo de dump lógico, sem colocar segredo na linha de comando do host:

```bash
mkdir -p backups
chmod 700 backups
docker compose --env-file infra/.env -f infra/docker-compose.yml exec -T db \
  sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb-dump --protocol=socket -uroot --single-transaction "$MARIADB_DATABASE"' \
  > "backups/cj-bank-$(date +%Y%m%d-%H%M%S).sql"
chmod 600 backups/*.sql
```

O diretório `backups/` deve permanecer fora do Git; confirme a política de `.gitignore` ou mova os dumps para um armazenamento restrito. **Restauração:** crie uma instância/volume de teste descartável, importe o dump nela e compare tabelas, contagens e testes de integridade; não aplique automaticamente sobre a instância ativa. Faça backup separado do PostgreSQL de Zabbix se desejar preservar histórico e usuários de monitoramento.

## Perfis opcionais

```bash
docker compose --env-file infra/.env -f infra/docker-compose.yml --profile mobile up -d mobile
# AUTOSCALER: requer avaliação de segurança prévia por montar /var/run/docker.sock:
docker compose --env-file infra/.env -f infra/docker-compose.yml --profile autoscaling up -d autoscaler
```

Mobile Expo na porta 8081 do host; `EXPO_PUBLIC_API_URL` precisa apontar ao host acessível ao dispositivo, sem jamais presumir que `localhost` no telefone é a máquina do Docker. Ver [guia mobile](../../apps/mobile/README.md).

## Testes e observações

`bash scripts/smoke-test.sh`, `bash scripts/test-firewall.sh`, `bash scripts/test-network.sh`, `bash scripts/validate-e2e.sh` e `bash scripts/validate-extreme.sh` existem, mas têm pré-condições próprias: leia os scripts antes de rodar contra dados persistentes e consulte [matriz](../VALIDATION_MATRIX.md). O validador extremo documenta que não reinicia a aplicação e não executa `down -v` contra o banco principal.
