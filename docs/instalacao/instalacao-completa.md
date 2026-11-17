# Instalação completa — CJ Bank

> Guia principal para Debian/Kali. Execute comandos na raiz do clone, preserve `.env`, certificados e volumes. Para arquitetura, limitações e opções, use o [índice](README.md).

## Instalação e primeiro start

**Caminho oficial recomendado (Debian/Kali): clone → ambiente → HTTPS → validação → acesso.** Este tutorial sobe a aplicação web completa de laboratório, os bancos, a borda TLS/firewall/gateways, as APIs, a geração de tráfego e a observabilidade (Grafana, Prometheus, Alertmanager, Loki, Alloy, exporters e Zabbix). O mobile e o autoscaler são perfis opcionais; SMTP exige credenciais externas para cadastro por e-mail.

### Segurança pós-quântica experimental (opcional)

Depois de preparar a instalação padrão, execute na raiz do clone:

~~~bash
bash scripts/up-pqc.sh
~~~

O modo experimental integra atestação ML-DSA-65 de comprovantes autorizados, teste de ML-KEM-768 e overlay TLS 1.3 híbrido X25519MLKEM768. A negociação deve ser comprovada pelo teste de handshake, depende de OpenSSL compatível e permite fallback clássico para outros clientes. Não é proteção pós-quântica de toda a arquitetura; mTLS, E2EE e KMS permanecem pendentes. Inclui dashboard Grafana **Banco Aurora — Segurança Pós-Quântica** e alerta Prometheus de erros de assinatura. Consulte [implementação, API, verificador e limites](../PQC_IMPLEMENTACAO.md). O start padrão continua disponível, sem modificações compulsórias de certificados ou volumes.

### Concorrência e escalabilidade

O backend usa um worker assíncrono por réplica, limites de admissão HTTP, pools MariaDB configuráveis com espera limitada, métricas por réplica e alertas de saturação. Configure a quantidade de réplicas e os limites no `.env` conforme [guia de concorrência](../CONCORRENCIA_ESCALABILIDADE.md). A arquitetura mantém as travas e idempotência do ledger; não declare capacidade de RPS sem medição controlada. A [fase 2](../ESCALABILIDADE_FASE2.md) adiciona fila durável, cache HTTP de assets, índices candidatos, dashboard de capacidade e autoscaler no host compatível com HTTPS/PQC (simulação padrão).

### Atalho — já tenho o CJBank instalado

Se a instalação existente está na main, o .env original está presente, Docker está disponível e não há alterações locais conflitantes, execute na pasta do seu clone:

~~~bash
cd ~/Projects/CJ-PROJECT && \
git pull --ff-only origin main && \
bash scripts/up-cjbank-local.sh && \
bash scripts/test-cjbank-local.sh
~~~

Esse é o caminho para ligar novamente **todos os serviços padrão**. Se o clone tiver outro nome, ajuste o cd. Não faça o procedimento de geração de senhas novamente. Para instalação nova, siga todas as etapas abaixo.

**Navegação:** [Pré-requisitos e clone](../historico/validacoes/readme-2026-11-17.md#1-preparar-o-linux-e-obter-a-main) · [Ambiente e segredos](../historico/validacoes/readme-2026-11-17.md#2-criar-e-configurar-infraenv) · [Start HTTPS](../historico/validacoes/readme-2026-11-17.md#3-subir-todo-o-cjbank-via-automação-https) · [Acessos e serviços](../historico/validacoes/readme-2026-11-17.md#4-conferir-serviços-e-acessar) · [Testes](../historico/validacoes/readme-2026-11-17.md#5-validação-técnica-e-aceite-funcional) · [Operação](../historico/validacoes/readme-2026-11-17.md#6-atualizar-reiniciar-parar-e-diagnosticar) · [Opcionais](../historico/validacoes/readme-2026-11-17.md#7-componentes-opcionais-e-configurações-adicionais) · [Monitoramento](../historico/validacoes/readme-2026-11-17.md#8-configuração-e-validação-da-observabilidade) · [Backups](../historico/validacoes/readme-2026-11-17.md#9-persistência-backup-e-migrações) · [Diagnóstico](../historico/validacoes/readme-2026-11-17.md#10-diagnóstico-de-falhas-passo-a-passo) · [Checklist](../historico/validacoes/readme-2026-11-17.md#11-checklist-de-entrega).

### 1. Preparar o Linux e obter a main

~~~bash
sudo apt update
sudo apt install -y git curl openssl ca-certificates libnss3-tools python3
docker --version
docker compose version
sudo systemctl enable --now docker
sudo docker info >/dev/null
~~~

Docker Engine e Compose **v2.24.4 ou mais recente** devem estar instalados (o overlay usa `!override`). Se não estiverem, siga a [instalação oficial do Docker Engine](https://docs.docker.com/engine/install/) e do [plugin Compose](https://docs.docker.com/compose/install/linux/), para sua distribuição. Execute os scripts de start como usuário normal, não com `sudo bash`.

#### Pré-flight do computador

~~~bash
uname -m
free -h
df -h .
nproc
sudo docker info >/dev/null && echo 'Docker OK'
sudo docker compose ls -a
sudo docker network ls
sudo docker volume ls
sudo ss -ltnp | grep -E ':(443|3001|3307|8082|9090|9093|9100|18080|3100)([[:space:]]|$)' || true
~~~

Como planejamento inicial, reserve 16 GB de RAM, 4+ CPUs lógicas e cerca de 30 GB livres para imagens, builds, logs e volumes (estimativa, não requisito homologado; confira a memória e o disco reais). O modo profundo demanda recursos adicionais. As portas dessa lista são as publicadas pela stack HTTPS padrão; 8081 é opcional para Metro/Expo. Se já houver listeners, identifique-os antes de iniciar; podem ser containers do próprio CJBank. Não pare serviços de terceiros, não apague redes/volumes para liberar portas. Se faltar Docker, instale pelos guias oficiais acima; não misture pacotes do Docker de origens incompatíveis. Em Windows/WSL ou macOS, os passos de confiança CA e Docker/systemd podem diferir; este roteiro é para Debian/Kali nativos.

**Instalação nova** (não execute sobre uma pasta já existente):

~~~bash
mkdir -p ~/Projects
git clone --branch main https://github.com/joao-henrike/CJ-PROJECT.git ~/Projects/CJ-PROJECT
cd ~/Projects/CJ-PROJECT
~~~

**Instalação existente**: entre no seu clone, inclusive se a pasta tiver outro nome. Confira a branch e preserve suas alterações antes de atualizar:

~~~bash
cd ~/Projects/CJ-PROJECT   # ajuste ao caminho do clone existente
git status -sb
git branch --show-current
~~~

Somente se estiver na `main` e depois de revisar alterações locais:

~~~bash
git pull --ff-only origin main
~~~

Se houver conflito ou estiver em outra branch, pare e siga o [guia por branch](../INSTALL_HTTPS_NEW_PC.md). Não force checkout/reset. Antes de atualizar uma instalação com dados importantes, faça [backup](../runbooks/BACKUP_RESTAURACAO.md).

### 2. Criar e configurar infra/.env

**Somente instalação nova, sem volumes anteriores que precisem ser recuperados.** Se perdeu o .env de uma instalação existente, restaure o arquivo original do backup; senhas novas não alteram as credenciais dentro dos bancos persistidos. O nome do projeto Compose identifica os volumes: não o altere em uma instalação existente.

Execute na raiz do clone. O bloco usa o modelo completo, gera segredos criptograficamente aleatórios, protege o arquivo e não o sobrescreve se já existir.

~~~bash
cd "$(git rev-parse --show-toplevel)" || exit 1
python3 - <<'PY'
from pathlib import Path
import os
import re
import secrets

p = Path("infra/.env")
if p.exists():
    os.chmod(p, 0o600)
    print("infra/.env existente preservado (inclusive COMPOSE_PROJECT_NAME).")
    raise SystemExit(0)

template = Path("infra/.env.example").read_text(encoding="utf-8")
keys = (
    "MARIADB_ROOT_PASSWORD", "DB_APP_PASSWORD", "JWT_SECRET",
    "GRAFANA_ADMIN_PASSWORD", "ZABBIX_DB_PASSWORD",
    "ZABBIX_ADMIN_PASSWORD", "ZABBIX_GRAFANA_PASSWORD",
    "ZABBIX_MARIADB_MONITOR_PASSWORD", "MFA_ENCRYPTION_KEY",
)
project = "cj-" + re.sub(r"[^a-z0-9_-]", "-", Path.cwd().name.lower())
lines, seen = [], set()
for line in template.splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        if key in seen:
            raise SystemExit(f"Chave duplicada no modelo: {key}")
        seen.add(key)
        if key in keys and not value.strip():
            line = f"{key}={secrets.token_hex(32)}"
        elif key == "COMPOSE_PROJECT_NAME":
            line = f"{key}={project}"
    lines.append(line)
for key in keys:
    if key not in seen:
        lines.append(f"{key}={secrets.token_hex(32)}")
if "COMPOSE_PROJECT_NAME" not in seen:
    lines.append(f"COMPOSE_PROJECT_NAME={project}")
os.umask(0o077)
with p.open("x", encoding="utf-8") as out:
    out.write("\n".join(lines) + "\n")
print("PASS: ambiente completo criado; segredos não exibidos.")
PY
~~~

Só use o nome gerado para uma instalação realmente nova; verifique `sudo docker compose ls -a` e `sudo docker volume ls` antes se já utilizou o CJBank neste host. Em clones existentes, mantenha o projeto original e as senhas. Não versione .env, chaves CA ou backups.

#### Validar o ambiente sem expor credenciais

Depois de gerar ou recuperar o .env, use este check de leitura:

~~~bash
python3 - <<'PY'
from pathlib import Path
import re
import stat

p = Path("infra/.env")
values = {}
for line in p.read_text(encoding="utf-8").splitlines():
    if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
        continue
    key, value = line.split("=", 1)
    key = key.strip()
    if key in values:
        raise SystemExit("FAIL: variável duplicada: " + key)
    values[key] = value.strip()
required = (
    "COMPOSE_PROJECT_NAME", "MARIADB_ROOT_PASSWORD", "MARIADB_DATABASE",
    "DB_APP_PASSWORD", "JWT_SECRET", "GRAFANA_ADMIN_USER",
    "GRAFANA_ADMIN_PASSWORD", "ZABBIX_DB_PASSWORD", "ZABBIX_ADMIN_PASSWORD",
    "ZABBIX_GRAFANA_PASSWORD", "ZABBIX_MARIADB_MONITOR_PASSWORD",
)
missing = [k for k in required if not values.get(k)]
if missing:
    raise SystemExit("FAIL: variáveis ausentes: " + ", ".join(missing))
for k in ("DB_APP_PASSWORD", "ZABBIX_MARIADB_MONITOR_PASSWORD"):
    if not re.fullmatch(r"[0-9a-fA-F]{32,}", values[k]):
        raise SystemExit("FAIL: formato hexadecimal inválido: " + k)
if len(values["JWT_SECRET"]) < 32:
    raise SystemExit("FAIL: JWT_SECRET curto")
secret_names = [k for k in required if k.endswith("PASSWORD") or k == "JWT_SECRET"]
if len({values[k] for k in secret_names}) != len(secret_names):
    raise SystemExit("FAIL: segredos reutilizados")
if stat.S_IMODE(p.stat().st_mode) & 0o077:
    raise SystemExit("FAIL: permissões; use chmod 600 infra/.env")
print("PASS: ambiente, formatos, permissões e segredos distintos")
PY
git check-ignore infra/.env
~~~

O script não exibe valores sensíveis; se um ambiente antigo tiver formato incompatível, examine a origem da configuração e faça rotação planejada, não simplesmente substitua senhas de volumes ativos.

| Grupo de variáveis | Responsabilidade |
|---|---|
| COMPOSE_PROJECT_NAME | Identidade do projeto, containers, redes e volumes |
| MARIADB_DATABASE / MARIADB_ROOT_PASSWORD | Banco transacional / credencial administrativa |
| DB_APP_PASSWORD | Usuário de execução bank_app |
| JWT_SECRET | Assinatura de sessões e derivação de chaves da aplicação |
| MFA_ENCRYPTION_KEY | Chave MFA pretendida; confira limite de encaminhamento no Compose |
| GRAFANA_ADMIN_USER / GRAFANA_ADMIN_PASSWORD | Administração do Grafana |
| ZABBIX_DB_PASSWORD | PostgreSQL de monitoramento |
| ZABBIX_ADMIN_PASSWORD | Administração do Zabbix |
| ZABBIX_GRAFANA_PASSWORD | Integração de leitura grafana_reader |
| ZABBIX_MARIADB_MONITOR_PASSWORD | Usuário zbx_monitor de métricas do MariaDB |
| HTTPS_BIND_ADDRESS / HTTPS_PORT | Bind e porta do TLS-edge; definidos pelo start local |
| PORTAL_BASE_URL / GOOGLE_CALLBACK_URL | Origem do portal e callback |
| GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET | OAuth externo opcional |
| SMTP_* | Cadastro com OTP de e-mail |
| SMS_PROVIDER_URL / SMS_PROVIDER_TOKEN | Provedor SMS opcional; não presumir integração ativa |
| EXPO_PUBLIC_API_URL / MOBILE_DEV_BIND_ADDRESS / API_BIND_ADDRESS / EXPO_TOKEN | Desenvolvimento mobile separado |

#### Configuração SMTP, OAuth e identidade

**Cadastro com verificação de e-mail:** a partir da implementação OTP, o SMTP é necessário para criar novas contas locais. Edite `nano infra/.env` e preencha com dados do seu próprio provedor:

| Variável | Configuração |
|---|---|
| `SMTP_HOST` | Servidor SMTP |
| `SMTP_PORT` | 587 (STARTTLS) ou 465 (SSL implícito) |
| `SMTP_USERNAME` | Usuário SMTP |
| `SMTP_PASSWORD` | Credencial SMTP |
| `SMTP_FROM_EMAIL` | Remetente verificado no provedor |
| `SMTP_SECURITY` | `starttls` ou `ssl` |

Sem SMTP, a stack pode iniciar, mas o cadastro local retorna HTTP 503; não há bypass de OTP no runtime principal. Veja [SMTP, contratos e testes](../EMAIL_VERIFICATION_SMTP.md). Google OAuth depende de OAuth Client ID/Secret e callback aceito pelo provedor; SMS depende de integração externa (não habilitado automaticamente). Não invente credenciais. A chave MFA é preservada, mas a configuração atual não a repassa explicitamente ao accounts-api; por padrão o código deriva a chave de JWT_SECRET.

### 3. Subir todo o CJBank via automação HTTPS

Da raiz do clone, valide a composição antes de iniciar e use o instalador já versionado:

~~~bash
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml config --quiet && \
bash scripts/up-cjbank-local.sh && \
bash scripts/test-cjbank-local.sh
~~~

O [up-cjbank-local.sh](../../scripts/up-cjbank-local.sh) prepara o hostname local em /etc/hosts, porta 443, URLs, CA e certificado SAN, com backup privado do .env. Ele chama [up-https.sh](../../scripts/up-https.sh), que confia a CA no Debian e nos perfis Firefox existentes, executa o build/start de todos os serviços padrão com os três arquivos Compose e aplica [migrate-email-signup.sh](../../scripts/migrate-email-signup.sh) (migração aditiva do OTP). O bootstrap dos bancos novos e do Zabbix acontece pelo Compose; o Grafana provisiona datasources/dashboards. O teste HTTPS verifica a resolução local, cadeia TLS, páginas e health das APIs sem ignorar certificados.

Abra o Firefox uma vez antes do start em um computador novo para criar o perfil. Se necessário, feche o navegador, execute `bash scripts/trust-dev-ca.sh` e abra-o novamente. Não use `curl -k` nem aceite avisos TLS como solução. O nome cjbank.com é apenas uma resolução local para 127.0.0.1; não é domínio público do projeto.

#### O que acontece por baixo da automação

| Ordem lógica | Ação |
|---|---|
| Preparação local | Resolve o hostname, impede mapeamento conflitante, ajusta URLs/bind preservando o .env |
| Certificados | Emite/reutiliza CA privada e leaf válido para cjbank.com e localhost; renova quando necessário |
| Trust local | Instala o certificado público da CA no Debian e perfis NSS/Firefox existentes |
| Compose | Combina base + HTTPS + segurança, baixa imagens, constrói componentes e inicia dependências |
| Dados | MariaDB inicializa schema/seed em volume novo; PostgreSQL do Zabbix inicia separadamente |
| Serviços | Gateway, gateways standby, frontend e APIs; firewall e proxy TLS na borda |
| Observabilidade | Exporters, Prometheus, Alertmanager, Loki, Alloy, Grafana e serviços Zabbix |
| Migração | Cria a tabela de desafios OTP se necessário, preservando os dados |
| Aceite automático | Checa TLS, SAN, rota principal, login e health HTTP |

A ordem de dependências é gerenciada pelo Compose, não por um start manual de cada container. O frontend, auth-service, accounts-api e payments-service declaram duas réplicas cada; o gateway standby não oferece failover automático. O load-generator produz tráfego sintético; para interrompê-lo temporariamente use dc stop load-generator depois de definir a função abaixo.

### 4. Conferir serviços e acessar

Use esta função na raiz do clone para todos os comandos operacionais do modo HTTPS (redefina em cada novo terminal):

~~~bash
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml \
    -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps -a
dc logs --tail=80 zabbix-bootstrap
~~~

Os serviços contínuos devem estar Running/healthy quando possuem healthcheck; zabbix-bootstrap é uma tarefa de inicialização que deve terminar com código 0. O perfil mobile e o autoscaling não precisam estar ativos. Não confunda Exited (0) do bootstrap com falha.

| Serviço | Acesso no próprio host |
|---|---|
| Aplicação principal | https://cjbank.com |
| Login | https://cjbank.com/login.html |
| Cadastro | https://cjbank.com/cadastro.html |
| Grafana | http://127.0.0.1:3001 |
| Zabbix | http://127.0.0.1:8082 |
| Prometheus | http://127.0.0.1:9090/targets |
| Alertmanager | http://127.0.0.1:9093 |
| Loki (API) | http://127.0.0.1:3100/ready |
| Node exporter | http://127.0.0.1:9100/metrics |
| cAdvisor | http://127.0.0.1:18080 |

- Aplicação: conta seed fictícia documentada `cliente1` / `teste123` (somente laboratório; caso o volume tenha sido alterado, use a conta de teste existente).
- Grafana: usuário de GRAFANA_ADMIN_USER, padrão admin; senha GRAFANA_ADMIN_PASSWORD.
- Zabbix: usuário Admin, senha ZABBIX_ADMIN_PASSWORD após bootstrap bem-sucedido. O usuário grafana_reader é para integração de leitura, não para administrar o Zabbix.
- MariaDB: localhost:3307 no modo padrão, banco MARIADB_DATABASE; usuário de aplicação bank_app. Mantenha segredos privados. Em volumes existentes, as credenciais persistidas podem ser diferentes se houve rotação.

Consulte as credenciais configuradas localmente em `infra/.env`; não as cole em chats, tickets ou commits. As portas da aplicação HTTP base 8080/8090 são removidas pelo overlay HTTPS.

#### Conferir exatamente o que está ativo

~~~bash
dc config --services
dc config --volumes
dc ps -a
sudo docker stats --no-stream
getent ahostsv4 cjbank.com | head -1
curl --noproxy '*' -fsS https://cjbank.com/tls-health
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt \
  -verify_hostname cjbank.com infra/.local-ca/server.crt
~~~

O /tls-health deve retornar tls-ok, e a verificação OpenSSL, OK. O comando docker stats inclui outros containers do host; use apenas para inspeção. Não execute dc config sem filtros para compartilhar a saída, pois o Compose renderiza segredos.

| Serviço Compose | Papel/estado esperado |
|---|---|
| tls-edge | HTTPS local, Running |
| firewall / gateway / gateway-standby | Borda e roteamento, Running |
| frontend / auth-service / accounts-api / payments-service | Aplicação e APIs, réplicas disponíveis |
| db / zabbix-db | MariaDB transacional e PostgreSQL independente, healthy |
| zabbix-server / zabbix-web / zabbix-agent2 | Monitoramento, Running/healthy quando aplicável |
| zabbix-bootstrap | Tarefa de provisionamento, Exited (0) |
| prometheus / alertmanager | Métricas e alertas |
| grafana / loki / alloy | Dashboards, armazenamento e encaminhamento de logs |
| node-exporter / cadvisor | Métricas do host e containers |
| load-generator | Tráfego sintético |
| mobile / autoscaler | Opcionais, somente quando ativados |

#### Entrar na aplicação e configurar funções

Use o usuário fictício de demonstração para testar o login, ou cadastre uma conta de laboratório com o SMTP previamente configurado. Teste saldo, extrato, transferências locais, Pix fictício, sessões, logout e MFA TOTP seguindo a interface. Não insira CPF, senhas ou dados bancários reais. O painel de gerência não dá privilégios automaticamente a todo usuário.

Para SMTP: edite o .env, reinicie via up-cjbank-local.sh e confirme cadastro/recebimento do código usando uma caixa de teste autorizada; o código não deve surgir nos logs. Para Google: siga [configuração OAuth](../historico/validacoes/readme-2026-11-17.md#configuração-de-variáveis-e-google-oauth), registrando o callback efetivo permitido pelo provedor; não presuma aceitação de domínio local/CA privada. MFA de transação usa TOTP; faça o enrollment pela interface com autenticador e conta fictícia. Verificação de telefone não está automaticamente operacional.

### 5. Validação técnica e aceite funcional

~~~bash
bash scripts/test-cjbank-local.sh

# O validador tem projeto fixo por padrão: use o nome efetivo do Compose.
# A configuração expandida passa apenas pelo pipe; só o nome é emitido.
project="$(dc config --format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["name"])')" &&
  test -n "$project" &&
  CJ_PROJECT="$project" CJ_DEEP=1 bash scripts/validate-cjbank-total.sh
~~~

O segundo comando é a validação geral com testes adicionais em ambiente temporário isolado. Revise o relatório privado indicado ao final (PASS/FAIL/WARN/SKIP); não publique logs sensíveis. O modo profundo pode consumir recursos do host. A validação não prova login real no navegador, entrega SMTP, OAuth, NFC, recuperação de desastre ou produção.

Checklist manual com dados fictícios:

- Firefox: abrir a aplicação com TLS confiável; testar login, dashboard, logout, cadastro com OTP (quando SMTP configurado) e operações de demonstração.
- Prometheus: conferir targets UP; Grafana: conferir datasources e dashboards provisionados e intervalos de coleta; Zabbix: conferir host MariaDB, últimos dados e bootstrap; Loki: conferir ingestão de logs.
- Não rode smoke-test.sh na stack persistente: ele altera saldo seed e não faz cleanup. O E2E que altera dados deve ser executado em stack completa segregada; consulte [catálogo de scripts](../../scripts/README.md).

### 6. Atualizar, reiniciar, parar e diagnosticar

Para voltar a subir, não recrie o .env. Da raiz do mesmo clone:

~~~bash
bash scripts/up-cjbank-local.sh && bash scripts/test-cjbank-local.sh
~~~

Para atualizar a main existente (depois de confirmar branch, working tree e backup):

~~~bash
git pull --ff-only origin main && \
bash scripts/up-cjbank-local.sh && \
bash scripts/test-cjbank-local.sh
~~~

Usando a função dc definida acima:

~~~bash
dc ps -a
dc logs --tail=100 tls-edge firewall gateway frontend
dc logs --tail=100 auth-service accounts-api payments-service db
dc logs --tail=100 grafana prometheus loki alloy zabbix-server zabbix-bootstrap
# Se necessário, rebuild somente do frontend:
dc up -d --build --no-deps frontend
# Parar preservando containers e volumes:
dc stop
~~~

Para erros de porta 443 ocupada, rede Docker sobreposta, certificados, bootstrap Zabbix, credenciais ou 502, consulte o [diagnóstico por sintoma](../INSTALL_HTTPS_NEW_PC.md#5-diagnóstico-rápido-de-problemas-recorrentes) e os [playbooks](../playbooks/README.md). Não use down -v, prune --volumes, nem altere o COMPOSE_PROJECT_NAME para tentar corrigir falhas. Subir um clone novo não restaura os dados do antigo.

### 7. Componentes opcionais e configurações adicionais

- **Mobile Expo/NFC:** perfil mobile, documentação [apps/mobile/README.md](../../apps/mobile/README.md) e [HTTPS/CA mobile](../MOBILE_HTTPS_CA.md). Requer endpoint HTTPS alcançável pelo dispositivo, certificado confiável e, para NFC, development build; o hostname loopback deste tutorial não funciona em outro aparelho. Após configurar a rede de laboratório e EXPO_PUBLIC_API_URL conforme o guia, use `dc --profile mobile up -d --build mobile` e `dc logs -f mobile`. Não exponha a stack à Internet.
- **Autoscaler:** perfil autoscaling, opcional e com acesso privilegiado ao Docker Engine. Revise [monitoramento e limites](../../monitoring/README.md) antes de ativar. Em laboratório dedicado e autorizado, `dc --profile autoscaling up -d --build autoscaler` inicia o componente opcional; não é requisito para o banco funcionar.
- **Migrações existentes:** o bootstrap inicial SQL só ocorre em volume novo; o script HTTPS aplica automaticamente a migração OTP. Para outras migrações, verifique schema, faça backup e siga a seção de banco e [scripts](../../scripts/README.md); não presuma que todo DDL é aplicado no start.
- **Modo HTTP histórico e branches antigas:** [histórico de instalação](../INSTALLATION_AND_TEST_HISTORY.md) e [guia por branch](../INSTALL_HTTPS_NEW_PC.md). Não misture os comandos do Compose base e dos overlays HTTPS para o mesmo projeto.

### 8. Configuração e validação da observabilidade

A instalação já provisiona os principais componentes. Não é necessário criar manualmente os quatro dashboards ou importar o template Zabbix quando o bootstrap conclui. Trabalhe sempre no mesmo projeto usando dc.

#### 8.1 Prometheus e Alertmanager

~~~bash
curl --noproxy '*' -fsS http://127.0.0.1:9090/-/ready
curl --noproxy '*' -fsS http://127.0.0.1:9093/-/ready
curl --noproxy '*' -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' | python3 -c 'import json,sys; d=json.load(sys.stdin); [print(t["labels"].get("job"),t.get("health"),t.get("lastError","")) for t in d["data"]["activeTargets"]]'
~~~

No navegador: http://127.0.0.1:9090/targets. Em Graph, consulte up e examine os jobs da aplicação e exporters. O valor 1 indica sucesso de scrape naquele momento; não substitui teste funcional. Em Alerts, revise regras e estados. Alertmanager está disponível em http://127.0.0.1:9093, mas nenhuma entrega externa de notificações está configurada por padrão; não presuma envio de e-mail ou webhook.

#### 8.2 Grafana — datasources e dashboards

1. Abra http://127.0.0.1:3001, use GRAFANA_ADMIN_USER e GRAFANA_ADMIN_PASSWORD da instalação.
2. Em Connections / Data sources, confira Prometheus, Loki e Zabbix; use a opção de testar a conexão quando disponível. Não substitua URLs internas por localhost (dentro do container isso aponta para o próprio Grafana).
3. Em Dashboards, abra a pasta Banco Aurora e confira os quatro dashboards provisionados. Selecione últimos 15–30 minutos e consulte dados após a coleta. O load-generator gera tráfego de exemplo.
4. Em Explore, escolha Prometheus ou Loki. Para métricas do MariaDB, use o datasource Zabbix; não há dashboard Zabbix dedicado provisionado no conjunto atual.

~~~bash
python3 scripts/validate-grafana-provisioning.py
curl --noproxy '*' -fsS http://127.0.0.1:3001/api/health
# Digite o usuário Grafana e depois a senha em prompt oculto:
(
  read -r -p 'Usuário Grafana (padrão admin): ' GRAFANA_ADMIN_USER
  export GRAFANA_ADMIN_USER="${GRAFANA_ADMIN_USER:-admin}"
  read -r -s -p 'Senha Grafana: ' GRAFANA_ADMIN_PASSWORD
  printf '\n'
  export GRAFANA_ADMIN_PASSWORD
  python3 scripts/check-grafana-dashboards.py
)
~~~

A checagem estática confirma quatro dashboards, 32 painéis e montagem de provisioning declarados; a checagem pela API confirma os títulos efetivamente importados. Nenhuma delas prova que todas as séries possuem dados; confira a consulta de cada painel e o intervalo de tempo.

| Dashboard versionado | Painéis declarados |
|---|---:|
| Banco Aurora — Visao Geral (v0.1) | 9 |
| Banco Aurora — Disponibilidade dos Serviços | 10 |
| Banco Aurora — Transações Bancárias | 8 |
| Banco Aurora — Segurança Pós-Quântica | 5 |

Os arquivos ficam em monitoring/grafana/provisioning/dashboards/json; preserve/provisione mudanças no Git. Consulte [Grafana](../../monitoring/grafana/README.md) para mais detalhes.

#### 8.3 Zabbix — provisionamento, MariaDB e saúde da integração

~~~bash
dc ps -a zabbix-db zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap
dc logs --tail=100 zabbix-bootstrap
~~~

Abra http://127.0.0.1:8082, entre como Admin com a credencial ZABBIX_ADMIN_PASSWORD. Em Data collection / Hosts, confira Banco Aurora - MariaDB (nome técnico bank-db-mariadb), template MySQL by Zabbix agent 2, agente zabbix-agent2:10050. Em Monitoring / Latest data, filtre o host e confira valores recentes (coleta pode levar alguns intervalos). O usuário zbx_monitor consulta somente as métricas autorizadas; grafana_reader é usado para integração de leitura.

O bootstrap deve terminar Exited (0). A main consultada em 17/11 contém a correção que preserva interfaces em host.update e só define interfaces em host.create. Se o erro de interface vinculada a itens aparecer, confira o commit e o código efetivamente executado, não apague o host/volume. A atualização documentada aqui não executou um novo teste desse bootstrap.

Se o bootstrap falhar, antes de qualquer reexecução verifique a disponibilidade da API Zabbix, PostgreSQL, DNS interno e credenciais persistidas. Após corrigir a causa e confirmar que não há bootstrap concorrente, pode reexecutar a tarefa existente com dc up -d zabbix-bootstrap e inspecionar os logs e código de saída. Consulte [Zabbix](../../monitoring/zabbix/README.md).

#### 8.4 Loki, Alloy, exporters e tráfego

~~~bash
curl --noproxy '*' -fsS http://127.0.0.1:3100/ready
curl --noproxy '*' -fsS http://127.0.0.1:9100/metrics | head -n 10
dc logs --tail=80 alloy loki
dc ps node-exporter cadvisor load-generator
~~~

Use Grafana Explore → Loki para selecionar labels disponíveis e conferir logs de containers. A página http://127.0.0.1:18080 corresponde ao cAdvisor; os alvos do Prometheus confirmam scrape dos exporters. Quando Loki está Ready mas Explore está vazio, confira Alloy, labels, intervalo de consulta e logs recentes. O script de validação geral também verifica a observabilidade. Evite alterar retenção ou limpar logs sem revisar o runbook.

### 9. Persistência, backup e migrações

Volumes declarados: mariadb_data, zabbix_db_data, grafana_data, prometheus_data, loki_data, alloy_data e mobile_node_modules. O primeiro contém o ledger fictício; o segundo contém dados do Zabbix. O uso do mesmo COMPOSE_PROJECT_NAME e .env é essencial para reencontrá-los.

#### 9.1 Backup lógico antes de mudanças

Da raiz e com dc definida, use os comandos do [runbook de backup](../runbooks/BACKUP_RESTAURACAO.md). Exemplo para bancos ativos:

~~~bash
(
  set -e
  umask 077
  mkdir -p backups
  chmod 700 backups
  stamp="$(date +%Y%m%d-%H%M%S)"
  maria="backups/cjbank-mariadb-$stamp.sql"
  zbx="backups/cjbank-zabbix-$stamp.sql"
  dc exec -T db sh -ec \
    'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb-dump --protocol=socket -uroot --single-transaction "$MARIADB_DATABASE"' > "$maria"
  dc exec -T zabbix-db sh -ec \
    'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$zbx"
  test -s "$maria" && test -s "$zbx"
  sha256sum "$maria" "$zbx"
)
~~~

Não versionar dumps. Esses backups NÃO incluem volumes dos dashboards/logs/métricas, .env e CA; preserve esses itens separadamente quando necessários, em armazenamento privado. Restaure somente em instalação segregada para validar integridade e compatibilidade; não importe dumps sobre a instância ativa como tentativa de diagnóstico.

#### 9.2 Migrações de bases existentes

Em volumes novos a inicialização aplica os scripts SQL de entrada. Em volumes já existentes, faça backup e confira o schema antes de rodar migrações. O start HTTPS chama migrate-email-signup.sh automaticamente. O catálogo [scripts/README.md](../../scripts/README.md) descreve migrate-db.sh (reaplica bootstrap base/roles, não é migração universal de schema), migrate-admin.sh (DDL gerencial) e operações de administração autorizada. Não execute todas indiscriminadamente e não altere JWT/chaves sem estratégia de rotação. Não use credenciais root para o runtime das APIs.

### 10. Diagnóstico de falhas passo a passo

Use dc na raiz do clone. Primeiro registre git rev-parse --short HEAD, git status -sb e dc ps -a. Depois isole o serviço que falhou em vez de reiniciar ou apagar tudo.

| Sintoma | Diagnóstico e ação |
|---|---|
| Compose não reconhece !override | Confira docker compose version; atualize o plugin para 2.24.4+ |
| .env ausente | Instalação nova: seção 2. Instalação existente: recupere segredos originais |
| Porta ocupada | sudo ss -ltnp; identifique o dono da porta, não interrompa outros projetos |
| Pool overlaps / redes sobrepostas | sudo docker network ls; inspecione CIDRs e VPN; revise configuração local e preserve redes alheias |
| Imagem/build falha | dc build NOME_DO_SERVIÇO; confira espaço, DNS e saída do build |
| Banco unhealthy / Access denied | dc logs --tail=100 db; confira se .env corresponde ao volume original |
| API unhealthy | dc logs --tail=100 auth-service accounts-api payments-service; confira banco, DNS e rotas |
| cjbank.com aponta para endereço público | getent ahostsv4 cjbank.com; execute instalador e resolva conflito local antes de acessar |
| Firefox rejeita CA | bash scripts/trust-dev-ca.sh como usuário normal; reinicie navegador e confira SAN/chain |
| 502 | dc logs --tail=100 tls-edge firewall gateway frontend; confira firewall interno 8082 |
| Zabbix-bootstrap Exited (1) | logs, API, PostgreSQL e credenciais; confira host.update na main atual |
| Grafana connection reset | dc ps grafana; dc logs --tail=100 grafana; confira /api/health e recursos |
| Grafana sem dados | Confira targets UP, datasource, intervalo e logs do serviço de coleta |
| Cadastro 503 | Configure SMTP real e confira logs sem revelar credenciais/OTP |
| Google 501 | OAuth não configurado; confira callback aceito e credenciais |
| Mobile não alcança backend | Loopback é o próprio dispositivo; siga o guia de rede HTTPS mobile separado |
| Teste procura containers inexistentes | Use CJ_PROJECT com o nome efetivo, conforme a seção 5 |

Comandos complementares de inspeção:

~~~bash
dc ps -a
dc logs --tail=100 tls-edge firewall gateway gateway-standby
dc exec -T firewall nginx -t
dc exec -T gateway nginx -t
dc exec -T tls-edge nginx -t
dc logs --tail=100 db zabbix-db zabbix-bootstrap grafana
sudo docker network ls
sudo docker volume ls
sudo docker compose ls -a
~~~

Se for necessário reconstruir apenas um componente após atualização pontual, use dc up -d --build --no-deps NOME_DO_SERVIÇO; isso não substitui migrações ou atualização de dependências. Para instalação completa, use novamente up-cjbank-local.sh. Se encontrar incompatibilidade na documentação histórica, priorize o fluxo HTTPS atual e consulte [playbooks](../playbooks/README.md).

### 11. Checklist de entrega

- [ ] Main e commit identificados; alterações locais preservadas.
- [ ] Docker Engine e Compose compatíveis; disco/RAM/portas disponíveis.
- [ ] .env original preservado ou criado para volume novo; segredos distintos e chmod 600.
- [ ] Hostname local, certificado e CA corretos; TLS confiável, sem ignorar validação.
- [ ] Todos os serviços padrão disponíveis; bootstrap Zabbix com saída 0.
- [ ] Frontend, login, dashboard e APIs testados com dados fictícios.
- [ ] SMTP real testado se cadastro for necessário; OAuth, SMS e Mobile somente se habilitados e validados.
- [ ] Prometheus targets, Grafana quatro dashboards, Zabbix itens recentes e Loki logs conferidos.
- [ ] Validador total executado para o projeto correto; falhas e warnings registrados.
- [ ] Backup e restauração isolada testados quando necessário.
- [ ] Procedimento de parada e reinício sem apagar dados conhecido.

### 12. Referência rápida das automações existentes

| Script | Caso de uso |
|---|---|
| scripts/up-cjbank-local.sh | Start completo HTTPS local e configuração de domínio |
| scripts/up-https.sh | Start HTTPS, confiança de CA, Compose, migração OTP |
| scripts/dev-ca.sh | Geração/reemissão de certificado local |
| scripts/trust-dev-ca.sh | Configuração de confiança Debian/Firefox |
| scripts/test-cjbank-local.sh | DNS, CA, HTTPS e health das APIs |
| scripts/validate-cjbank-total.sh | Validação geral com CJ_PROJECT e CJ_DEEP opcionais |
| scripts/validate-grafana-provisioning.py | Validação estática de provisionamento |
| scripts/check-grafana-dashboards.py | Validação de dashboards pela API |
| scripts/migrate-email-signup.sh | Migração OTP aditiva, chamada no start HTTPS |
| scripts/migrate-db.sh / scripts/migrate-admin.sh | Operações de schema separadas; backup antes |
| scripts/validate-extreme.sh | Auditoria complementar; revisar modo e escopo |
| scripts/validate-e2e.sh / scripts/smoke-test.sh | Testes que alteram dados; somente stack segregada/descartável |

Consulte [catálogo operacional completo](../../scripts/README.md). O README não executa comandos automaticamente no computador; o operador deve seguir as etapas e registrar os resultados.

> Procedimento atualizado em 17/11/2026 a partir dos scripts e configurações versionados; deve ser validado no host de destino. Não é uma comprovação de execução integral ou de homologação da aplicação.

## Atualização de escalabilidade

A fase mais recente usa réplicas configuráveis, filas duráveis e um autoscaler no host. Consulte [concorrência](../escalabilidade/concorrencia.md) e [evolução](../escalabilidade/evolucao.md). São cinco dashboards versionados (42 painéis), sem afirmação de coleta real em cada instalação. Não ative o autoscaler legado junto com o novo.
