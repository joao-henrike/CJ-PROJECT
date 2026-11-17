# CJ-PROJECT — instalação, execução, testes e histórico operacional

> **Guia histórico iniciado em 03/11/2026; complementado em 14/11/2026 com HTTPS local confirmado.** Este guia consolida o procedimento operacional solicitado para a `main`: baixar, configurar, subir a stack Docker Compose e validar aplicação, redes, segurança, observabilidade e dashboards Grafana. **É um roteiro de execução, não um relatório de testes executados na máquina do leitor.**
>
> Escopo: Debian/Kali Linux (host com Docker Engine + Compose v2), laboratório com contas, Pix e pagamentos fictícios. Fontes: `infra/docker-compose.yml`, `infra/docker-compose.test.yml`, `infra/.env.example`, `scripts/`, `monitoring/`. Consulte também [runbook de operações](../../OPERATIONS_RUNBOOK.md) e [matriz de validação](../../VALIDATION_MATRIX.md).

## 1. Preparar o host

Pré-requisitos: Git, curl, OpenSSL, Python 3 e Docker Engine com Compose v2. Na distribuição Debian/Kali:

```bash
sudo apt update
sudo apt install -y git curl openssl python3 jq
docker --version
docker compose version
sudo systemctl enable --now docker
sudo docker info >/dev/null && echo "Docker Engine acessível"
```

Se não houver Docker/Compose instalados, siga a [instalação oficial](https://docs.docker.com/engine/install/) e [plugin Compose](https://docs.docker.com/compose/install/linux/) antes de continuar. Os testes de frontend que usam Node exigem Node.js adicional; para a stack principal, Node é executado nos containers.

**Portas no modo HTTP base**: 8080 (borda), 8090 (standby manual), 3307 (MariaDB administrativo), 3001 (Grafana), 9090 (Prometheus), 9093 (Alertmanager), 3100 (Loki), 8082 (Zabbix Web), 18080 (cAdvisor) e 9100 (node-exporter). Porta 8081 é reservada ao perfil opcional `mobile`. Confirme também que `172.30.10.0/24` até `172.30.60.0/24` não conflitam com redes locais/VPN existentes.

## 2. Baixar ou atualizar a main

Instalação nova:

```bash
mkdir -p ~/Projects
git clone --branch main --single-branch \
  https://github.com/joao-henrike/CJ-PROJECT.git \
  ~/Projects/CJ-PROJECT
cd ~/Projects/CJ-PROJECT
git branch --show-current
git log -1 --oneline
```

Clone existente (revise alterações locais antes de atualizar, nunca rode `reset --hard` automaticamente):

```bash
cd ~/Projects/CJ-PROJECT
git status -sb
git pull --ff-only origin main
```

O repositório pode exigir autenticação GitHub dependendo da visibilidade/permissões da conta.

## 3. Configurar infra/.env sem expor segredos

Execute na raiz. O bloco cria o arquivo quando ausente e preenche **somente segredos vazios**, sem substituição dos já existentes:

```bash
cd ~/Projects/CJ-PROJECT
test -f infra/.env || cp infra/.env.example infra/.env

python3 - <<'PY'
from pathlib import Path
import secrets

path = Path("infra/.env")
keys = {
    "MARIADB_ROOT_PASSWORD", "DB_APP_PASSWORD", "JWT_SECRET",
    "GRAFANA_ADMIN_PASSWORD", "ZABBIX_DB_PASSWORD",
    "ZABBIX_ADMIN_PASSWORD", "ZABBIX_GRAFANA_PASSWORD",
    "ZABBIX_MARIADB_MONITOR_PASSWORD", "MFA_ENCRYPTION_KEY",
}
lines, found = path.read_text().splitlines(), set()
result = []
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        if key in keys:
            found.add(key)
            if not value.strip():
                line = f"{key}={secrets.token_hex(32)}"
    result.append(line)
for key in sorted(keys - found):
    result.append(f"{key}={secrets.token_hex(32)}")
path.write_text("\n".join(result) + "\n")
path.chmod(0o600)
print("Variáveis configuradas sem exibir senhas.")
PY

sudo docker compose --env-file infra/.env \
  -f infra/docker-compose.yml config --quiet
```

**Importante:** `infra/.env` não deve ser commitado ou compartilhado; no `infra/.env.example` as integrações Google OAuth e SMS são opcionais. Não gere novas senhas para um banco persistido já existente sem planejar a rotação dentro do banco. No uso local, mantenha `API_BIND_ADDRESS=127.0.0.1`.

## 4A. Iniciar pela URL local HTTPS atual (recomendado)

**Novo fluxo de instalação e recuperação confirmado pelo operador em 14/11/2026 (Debian):**

```bash
cd ~/Projects/CJ-PROJECT
git status -sb
git pull --ff-only origin main
bash -n scripts/up-cjbank-local.sh scripts/dev-ca.sh scripts/up-https.sh scripts/trust-dev-ca.sh scripts/test-cjbank-local.sh
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh
```

Configure `infra/.env` com segredos distintos antes do primeiro start. Os scripts são executados como usuário normal e podem pedir `sudo` para instalar a CA no Debian, configurar a entrada local em `/etc/hosts` e operar Docker. O novo `scripts/test-cjbank-local.sh` é de **leitura apenas** (não mexe em hosts, CA nem volumes); foi adicionado para automatizar as verificações já confirmadas por comandos isolados, mas seu próprio resultado no Debian precisa ser registrado após a instalação.

**URL resultante:** `https://cjbank.com`, resolvida apenas no próprio host em `127.0.0.1:443`. O certificado de servidor tem SAN `cjbank.com`; a CA permanece privada. `infra/.env` terá `HTTPS_PORT=443`, `HTTPS_BIND_ADDRESS=127.0.0.1` e URLs do portal/callback com essa origem. Backup privado da configuração anterior: `infra/.local-ca/env-before-local-cjbank.bak`. A execução **não** remove dados MariaDB/Zabbix. Ao usar os overlays, o firewall deixa de publicar HTTP 8080/8090 no host.

```bash
getent ahostsv4 cjbank.com | head
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt \
  -verify_hostname cjbank.com infra/.local-ca/server.crt
curl --noproxy '*' -I https://cjbank.com
for rota in / /login.html /api/auth/health /api/accounts/health /api/payments/health; do
  curl --noproxy '*' --fail --silent --show-error -o /dev/null \
    -w "$rota -> HTTP %{http_code}\\n" "https://cjbank.com$rota"
done
```

**Evidência de execução:** certificado validado `OK`, HTTPS `200` sem `-k`, e cinco rotas acima `HTTP 200` no Debian. **Ainda não comprovado:** fluxo de login e dashboard interativos no Firefox em `cjbank.com`, OAuth, mobile/NFC, renovação cron e HA. Depois de iniciar, reinicie o Firefox para atualizar a confiança em CA local.

**Nota Zabbix:** o operador corrigiu localmente a falha de `host.update` com interface ligada a item e obteve `Zabbix bootstrap completed`. O `monitoring/zabbix/bootstrap.py` publicado na `main` ainda continha o payload `interfaces` em `host.update` na consulta de 14/11; não trate o fix local como commit já integrado.

Documentação completa de arquitetura, causa dos problemas, segurança, rollback e validação: [HTTPS local CJ Bank](../../instalacao/https-local.md).

## 4. Iniciar a stack padrão (modo HTTP base legado)

```bash
cd ~/Projects/CJ-PROJECT
sudo docker compose --env-file infra/.env \
  -f infra/docker-compose.yml up -d --build

sudo docker compose --env-file infra/.env \
  -f infra/docker-compose.yml ps
```

O Compose sobe firewall, gateway e standby manual, frontend, Auth, Accounts, Payments, MariaDB e os serviços de monitoramento/observabilidade. Existem duas réplicas declaradas do frontend e de cada uma das três APIs. O perfil `mobile` e o `autoscaling` **não** fazem parte do start padrão.

## 5. URLs locais e health checks

**No modo HTTPS ativado com `up-cjbank-local.sh`, use `https://cjbank.com` para frontend/APIs.** A tabela seguinte documenta o **modo Compose base**, sem overlay HTTPS, e as outras ferramentas que mantêm portas locais.

| Interface | URL local | Natureza |
| --- | --- | --- |
| Aplicação CJ Bank — HTTPS local atual | https://cjbank.com | Apenas no Debian configurado com `up-cjbank-local.sh` |
| Aplicação CJ Bank — base HTTP | http://127.0.0.1:8080 | Frontend/API somente sem overlay HTTPS |
| Grafana | http://127.0.0.1:3001 | Dashboards (pasta **Banco Aurora**) |
| Prometheus | http://127.0.0.1:9090/targets | Targets |
| Zabbix Web | http://127.0.0.1:8082 | Monitoramento MariaDB |
| Alertmanager | http://127.0.0.1:9093 | Alertas |
| cAdvisor | http://127.0.0.1:18080 | Métricas de container |
| Loki | http://127.0.0.1:3100/ready | Readiness |
| node-exporter | http://127.0.0.1:9100/metrics | Métricas de host |

```bash
curl -fsS http://127.0.0.1:8080/firewall-health
curl -fsS http://127.0.0.1:8080/api/auth/health
curl -fsS http://127.0.0.1:8080/api/accounts/health
curl -fsS http://127.0.0.1:8080/api/payments/health
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:3100/ready
curl -fsS http://127.0.0.1:3001/api/health
curl -fsS http://127.0.0.1:9093/-/healthy
curl -fsS -o /dev/null -w 'cAdvisor HTTP %{http_code}\n' http://127.0.0.1:18080/metrics
curl -fsS -o /dev/null -w 'node-exporter HTTP %{http_code}\n' http://127.0.0.1:9100/metrics
```

Um healthcheck positivo não garante todas as funções do produto. Utilize contas de teste fictícias; não execute operações reais.

## 6. Grafana — importação automática e teste completo

Os arquivos no repositório em `monitoring/grafana/provisioning/dashboards/json/` são montados na inicialização e o provider relê os arquivos periodicamente. Os dashboards esperados são:

| Dashboard | Arquivo | Painéis |
| --- | --- | ---: |
| Banco Aurora — Visão Geral | `overview.json` | 9 |
| Disponibilidade dos Serviços | `disponibilidade-servicos.json` | 10 |
| Transações Bancárias | `transacoes-bancarias.json` | 8 |
| **Total** | **3 dashboards** | **27** |

```bash
python3 scripts/validate-grafana-provisioning.py

GRAFANA_ADMIN_USER="$(sed -n 's/^GRAFANA_ADMIN_USER=//p' infra/.env)" \
GRAFANA_ADMIN_PASSWORD="$(sed -n 's/^GRAFANA_ADMIN_PASSWORD=//p' infra/.env)" \
python3 scripts/check-grafana-dashboards.py
```

O segundo teste usa a API real do Grafana e confirma a importação de todos os três dashboards. Segredos não aparecem no comando como valores literais.

**Evidência histórica:** em 03/11/2026, o job independente **Validate Grafana dashboard auto-import** do [GitHub Actions #41727803049](https://github.com/joao-henrike/CJ-PROJECT/actions/runs/41727803049) concluiu `success`, com o log `OK: Grafana API confirms all 3 dashboards were provisioned`. Isso demonstra o provisionamento nessa execução, **não** garante séries de métricas após um start sem tráfego. A suíte geral no mesmo workflow terminou com falha em teste legado da Accounts API, descrita na [matriz](../../VALIDATION_MATRIX.md).

## 7. Testes de segurança, redes e funcionalidades

Após a aplicação estar saudável, execute os testes conforme o risco de alteração de dados:

| Teste | Comando | Efeito/observação |
| --- | --- | --- |
| Firewall | `bash scripts/test-firewall.sh` | Sonda HTTP, CORS, bloqueio de rotas e métodos |
| Redes Docker | `sudo bash scripts/test-network.sh` | Sonda redes internas, MariaDB, logs/Loki e Zabbix; gera probes efêmeros |
| Backend isolado | ver bloco abaixo | MariaDB de **teste** com tmpfs, separado da aplicação |
| E2E funcional | `bash scripts/validate-e2e.sh` | Cria usuário fictício temporário, realiza alterações e tenta limpar ao final |
| Auditoria extrema | `bash scripts/validate-extreme.sh` | Executa múltiplas verificações, builds e testes isolados; gera log em `/tmp` |
| Smoke test legado | `bash scripts/smoke-test.sh` | **Altera contas seed, movimenta saldos fictícios e deixa registros**; usar apenas em ambiente descartável |

**Testes backend em banco temporário** (não roda no volume MariaDB da stack principal):

```bash
sudo docker compose -f infra/docker-compose.test.yml \
  up --build --abort-on-container-exit --exit-code-from backend-tests

# Limpa SOMENTE os volumes efêmeros/isolados do projeto de testes:
sudo docker compose -f infra/docker-compose.test.yml down -v
```

**Testes de ponta a ponta e auditoria:**

```bash
bash scripts/test-firewall.sh
sudo bash scripts/test-network.sh
bash scripts/validate-e2e.sh
bash scripts/validate-extreme.sh
```

`validate-e2e.sh` tenta excluir os dados do seu usuário temporário mesmo em erro, mas a limpeza pode falhar; examine o relatório se a execução for interrompida. O validador extremo **não** faz `down -v` no Compose principal, mas pode construir imagens, consumir CPU/RAM, escrever dados temporários e iniciar probes. Antes de testar contra dados valiosos, use backup e/ou instalação descartável.

**Falha conhecida em 03/11/2026:** `tests/integration/test_hardening.py::test_esquema_do_authorization_nao_e_conferido_como_sempre_foi_no_node` esperava `200` ao enviar `Authorization: Token ...`, mas o backend atual retornou `401`. O histórico de CI tem evidência dessa falha e ela não foi corrigida por esta documentação. Não afirmar que a bateria completa está verde.

## 8. Mobile e autoscaler (opcionais)

```bash
sudo docker compose --profile mobile --env-file infra/.env \
  -f infra/docker-compose.yml up -d --build mobile

sudo docker compose --profile mobile --env-file infra/.env \
  -f infra/docker-compose.yml logs --tail=100 mobile
```

Para o aparelho na LAN, `EXPO_PUBLIC_API_URL` deve apontar ao host correto e o firewall do host deve restringir o endereço. NFC NDEF nativo requer *development build* compatível, não Expo Go. O autoscaler (`--profile autoscaling`) monta `/var/run/docker.sock` e não deve ser ativado sem revisão de segurança.

## 9. Diagnóstico e parada sem perda de dados

```bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=100
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps
sudo docker stats --no-stream
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml down
```

`down` sem `-v` preserva volumes persistentes. Não executar `docker volume prune`, `docker system prune` ou `down -v` no ambiente principal sem backup e revisão explícita. Os relatórios locais `/tmp/cj-bank-e2e-*.log` e `/tmp/cj-project-validation-*.log` ajudam a auditar as verificações; não publique logs contendo credenciais/dados pessoais.

## 10. Checklist de execução (para registrar em cada instalação)

- [ ] Branch e commit registrados; nenhuma alteração local perdida
- [ ] Dependências Docker/Compose acessíveis
- [ ] `infra/.env` criado com segredos fortes e não versionado
- [ ] `docker compose config --quiet` aprovado
- [ ] `docker compose up -d --build` executado com sucesso
- [ ] Réplicas e containers saudáveis via `ps`
- [ ] HTTP / APIs / exporters e redes testados
- [ ] Grafana: validação estática + importação real de 3 dashboards confirmada
- [ ] Backend executado no MariaDB efêmero
- [ ] E2E com usuário fictício e limpeza confirmada
- [ ] Auditoria extrema concluída, com FAIL/WARN/SKIP documentados
- [ ] Backups, logs e limites de segurança revisados

**Campos sugeridos para registrar evidências de uma execução:** data/hora, OS/versão Docker, SHA de commit, `docker compose ps`, logs da CI, relatório E2E, relatório extremo, observações/erros e impacto sobre dados de teste.

## 11. Próxima etapa planejada

Após estabilizar a stack e as verificações, a proposta de continuidade é **modernizar o frontend** com base nas [oito referências visuais fornecidas](../../roadmap/redesign-frontend.md). Esta é uma **fase futura, não implementada**. A seleção visual e o design system não alteram por si só nenhuma função bancária real.
