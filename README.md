<p align="center">
  <img src="assets/cj-bank-banner.jpg" alt="CJ BANK" width="100%" />
</p>

# CJ Bank — Plataforma de demonstração bancária e governança em cibersegurança

> **Documentação atualizada em 17/11/2026:** [Centro de documentação](docs/README.md) · **[Instalação em outro PC: HTTPS, domínio e recuperação de branches](docs/INSTALL_HTTPS_NEW_PC.md)** · [HTTPS local cjbank.com — operação e histórico](docs/HTTPS_LOCAL_CJBANK.md). Os procedimentos do modo HTTP original e os testes históricos permanecem documentados, mas não representam a URL efetiva de quem ativou o overlay HTTPS.

Projeto acadêmico de um banco fictício, executado em Docker Compose, com frontend, APIs Python/FastAPI, MariaDB 11.4 transacional (e PostgreSQL dedicado ao Zabbix), proxy reverso, firewall HTTP, monitoramento, logs centralizados e um autoscaler opcional.

> **Aviso:** todos os clientes, saldos, chaves e pagamentos são dados de laboratório. O Pix é simulado no ledger local: não existe integração com SPI/DICT do Banco Central e nenhuma movimentação real de dinheiro. Não use este repositório como sistema bancário de produção.

## Instalação e primeiro start

**Caminho oficial recomendado (Debian/Kali): clone → ambiente → HTTPS → validação → acesso.** Este tutorial sobe a aplicação web completa de laboratório, os bancos, a borda TLS/firewall/gateways, as APIs, a geração de tráfego e a observabilidade (Grafana, Prometheus, Alertmanager, Loki, Alloy, exporters e Zabbix). O mobile e o autoscaler são perfis opcionais; SMTP exige credenciais externas para cadastro por e-mail.

### Segurança pós-quântica experimental (opcional)

Depois de preparar a instalação padrão, execute na raiz do clone:

~~~bash
bash scripts/up-pqc.sh
~~~

O modo experimental integra atestação ML-DSA-65 de comprovantes autorizados, teste de ML-KEM-768 e overlay TLS 1.3 híbrido X25519MLKEM768. A negociação deve ser comprovada pelo teste de handshake, depende de OpenSSL compatível e permite fallback clássico para outros clientes. Não é proteção pós-quântica de toda a arquitetura; mTLS, E2EE e KMS permanecem pendentes. Inclui dashboard Grafana **Banco Aurora — Segurança Pós-Quântica** e alerta Prometheus de erros de assinatura. Consulte [implementação, API, verificador e limites](docs/PQC_IMPLEMENTACAO.md). O start padrão continua disponível, sem modificações compulsórias de certificados ou volumes.

### Concorrência e escalabilidade

O backend usa um worker assíncrono por réplica, limites de admissão HTTP, pools MariaDB configuráveis com espera limitada, métricas por réplica e alertas de saturação. Configure a quantidade de réplicas e os limites no `.env` conforme [guia de concorrência](docs/CONCORRENCIA_ESCALABILIDADE.md). A arquitetura mantém as travas e idempotência do ledger; não declare capacidade de RPS sem medição controlada. A [fase 2](docs/ESCALABILIDADE_FASE2.md) adiciona fila durável, cache HTTP de assets, índices candidatos, dashboard de capacidade e autoscaler no host compatível com HTTPS/PQC (simulação padrão).

### Atalho — já tenho o CJBank instalado

Se a instalação existente está na main, o .env original está presente, Docker está disponível e não há alterações locais conflitantes, execute na pasta do seu clone:

~~~bash
cd ~/Projects/CJ-PROJECT && \
git pull --ff-only origin main && \
bash scripts/up-cjbank-local.sh && \
bash scripts/test-cjbank-local.sh
~~~

Esse é o caminho para ligar novamente **todos os serviços padrão**. Se o clone tiver outro nome, ajuste o cd. Não faça o procedimento de geração de senhas novamente. Para instalação nova, siga todas as etapas abaixo.

**Navegação:** [Pré-requisitos e clone](#1-preparar-o-linux-e-obter-a-main) · [Ambiente e segredos](#2-criar-e-configurar-infraenv) · [Start HTTPS](#3-subir-todo-o-cjbank-via-automação-https) · [Acessos e serviços](#4-conferir-serviços-e-acessar) · [Testes](#5-validação-técnica-e-aceite-funcional) · [Operação](#6-atualizar-reiniciar-parar-e-diagnosticar) · [Opcionais](#7-componentes-opcionais-e-configurações-adicionais) · [Monitoramento](#8-configuração-e-validação-da-observabilidade) · [Backups](#9-persistência-backup-e-migrações) · [Diagnóstico](#10-diagnóstico-de-falhas-passo-a-passo) · [Checklist](#11-checklist-de-entrega).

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

Se houver conflito ou estiver em outra branch, pare e siga o [guia por branch](docs/INSTALL_HTTPS_NEW_PC.md). Não force checkout/reset. Antes de atualizar uma instalação com dados importantes, faça [backup](docs/runbooks/BACKUP_RESTAURACAO.md).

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

Sem SMTP, a stack pode iniciar, mas o cadastro local retorna HTTP 503; não há bypass de OTP no runtime principal. Veja [SMTP, contratos e testes](docs/EMAIL_VERIFICATION_SMTP.md). Google OAuth depende de OAuth Client ID/Secret e callback aceito pelo provedor; SMS depende de integração externa (não habilitado automaticamente). Não invente credenciais. A chave MFA é preservada, mas a configuração atual não a repassa explicitamente ao accounts-api; por padrão o código deriva a chave de JWT_SECRET.

### 3. Subir todo o CJBank via automação HTTPS

Da raiz do clone, valide a composição antes de iniciar e use o instalador já versionado:

~~~bash
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml config --quiet && \
bash scripts/up-cjbank-local.sh && \
bash scripts/test-cjbank-local.sh
~~~

O [up-cjbank-local.sh](scripts/up-cjbank-local.sh) prepara o hostname local em /etc/hosts, porta 443, URLs, CA e certificado SAN, com backup privado do .env. Ele chama [up-https.sh](scripts/up-https.sh), que confia a CA no Debian e nos perfis Firefox existentes, executa o build/start de todos os serviços padrão com os três arquivos Compose e aplica [migrate-email-signup.sh](scripts/migrate-email-signup.sh) (migração aditiva do OTP). O bootstrap dos bancos novos e do Zabbix acontece pelo Compose; o Grafana provisiona datasources/dashboards. O teste HTTPS verifica a resolução local, cadeia TLS, páginas e health das APIs sem ignorar certificados.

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

Para SMTP: edite o .env, reinicie via up-cjbank-local.sh e confirme cadastro/recebimento do código usando uma caixa de teste autorizada; o código não deve surgir nos logs. Para Google: siga [configuração OAuth](#configuração-de-variáveis-e-google-oauth), registrando o callback efetivo permitido pelo provedor; não presuma aceitação de domínio local/CA privada. MFA de transação usa TOTP; faça o enrollment pela interface com autenticador e conta fictícia. Verificação de telefone não está automaticamente operacional.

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
- Não rode smoke-test.sh na stack persistente: ele altera saldo seed e não faz cleanup. O E2E que altera dados deve ser executado em stack completa segregada; consulte [catálogo de scripts](scripts/README.md).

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

Para erros de porta 443 ocupada, rede Docker sobreposta, certificados, bootstrap Zabbix, credenciais ou 502, consulte o [diagnóstico por sintoma](docs/INSTALL_HTTPS_NEW_PC.md#5-diagnóstico-rápido-de-problemas-recorrentes) e os [playbooks](docs/playbooks/README.md). Não use down -v, prune --volumes, nem altere o COMPOSE_PROJECT_NAME para tentar corrigir falhas. Subir um clone novo não restaura os dados do antigo.

### 7. Componentes opcionais e configurações adicionais

- **Mobile Expo/NFC:** perfil mobile, documentação [apps/mobile/README.md](apps/mobile/README.md) e [HTTPS/CA mobile](docs/MOBILE_HTTPS_CA.md). Requer endpoint HTTPS alcançável pelo dispositivo, certificado confiável e, para NFC, development build; o hostname loopback deste tutorial não funciona em outro aparelho. Após configurar a rede de laboratório e EXPO_PUBLIC_API_URL conforme o guia, use `dc --profile mobile up -d --build mobile` e `dc logs -f mobile`. Não exponha a stack à Internet.
- **Autoscaler:** perfil autoscaling, opcional e com acesso privilegiado ao Docker Engine. Revise [monitoramento e limites](monitoring/README.md) antes de ativar. Em laboratório dedicado e autorizado, `dc --profile autoscaling up -d --build autoscaler` inicia o componente opcional; não é requisito para o banco funcionar.
- **Migrações existentes:** o bootstrap inicial SQL só ocorre em volume novo; o script HTTPS aplica automaticamente a migração OTP. Para outras migrações, verifique schema, faça backup e siga a seção de banco e [scripts](scripts/README.md); não presuma que todo DDL é aplicado no start.
- **Modo HTTP histórico e branches antigas:** [histórico de instalação](docs/INSTALLATION_AND_TEST_HISTORY.md) e [guia por branch](docs/INSTALL_HTTPS_NEW_PC.md). Não misture os comandos do Compose base e dos overlays HTTPS para o mesmo projeto.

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

Os arquivos ficam em monitoring/grafana/provisioning/dashboards/json; preserve/provisione mudanças no Git. Consulte [Grafana](monitoring/grafana/README.md) para mais detalhes.

#### 8.3 Zabbix — provisionamento, MariaDB e saúde da integração

~~~bash
dc ps -a zabbix-db zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap
dc logs --tail=100 zabbix-bootstrap
~~~

Abra http://127.0.0.1:8082, entre como Admin com a credencial ZABBIX_ADMIN_PASSWORD. Em Data collection / Hosts, confira Banco Aurora - MariaDB (nome técnico bank-db-mariadb), template MySQL by Zabbix agent 2, agente zabbix-agent2:10050. Em Monitoring / Latest data, filtre o host e confira valores recentes (coleta pode levar alguns intervalos). O usuário zbx_monitor consulta somente as métricas autorizadas; grafana_reader é usado para integração de leitura.

O bootstrap deve terminar Exited (0). A main consultada em 17/11 contém a correção que preserva interfaces em host.update e só define interfaces em host.create. Se o erro de interface vinculada a itens aparecer, confira o commit e o código efetivamente executado, não apague o host/volume. A atualização documentada aqui não executou um novo teste desse bootstrap.

Se o bootstrap falhar, antes de qualquer reexecução verifique a disponibilidade da API Zabbix, PostgreSQL, DNS interno e credenciais persistidas. Após corrigir a causa e confirmar que não há bootstrap concorrente, pode reexecutar a tarefa existente com dc up -d zabbix-bootstrap e inspecionar os logs e código de saída. Consulte [Zabbix](monitoring/zabbix/README.md).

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

Da raiz e com dc definida, use os comandos do [runbook de backup](docs/runbooks/BACKUP_RESTAURACAO.md). Exemplo para bancos ativos:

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

Em volumes novos a inicialização aplica os scripts SQL de entrada. Em volumes já existentes, faça backup e confira o schema antes de rodar migrações. O start HTTPS chama migrate-email-signup.sh automaticamente. O catálogo [scripts/README.md](scripts/README.md) descreve migrate-db.sh (reaplica bootstrap base/roles, não é migração universal de schema), migrate-admin.sh (DDL gerencial) e operações de administração autorizada. Não execute todas indiscriminadamente e não altere JWT/chaves sem estratégia de rotação. Não use credenciais root para o runtime das APIs.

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

Se for necessário reconstruir apenas um componente após atualização pontual, use dc up -d --build --no-deps NOME_DO_SERVIÇO; isso não substitui migrações ou atualização de dependências. Para instalação completa, use novamente up-cjbank-local.sh. Se encontrar incompatibilidade na documentação histórica, priorize o fluxo HTTPS atual e consulte [playbooks](docs/playbooks/README.md).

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

Consulte [catálogo operacional completo](scripts/README.md). O README não executa comandos automaticamente no computador; o operador deve seguir as etapas e registrar os resultados.

> Procedimento atualizado em 17/11/2026 a partir dos scripts e configurações versionados; deve ser validado no host de destino. Não é uma comprovação de execução integral ou de homologação da aplicação.

## Documentação técnica integral da `main` (16/11/2026)

**Para executar o projeto, comece pela [instalação completa](#instalação-e-primeiro-start). Para consulta técnica, use o [Centro de documentação](docs/README.md)**. A auditoria da `main` organiza todas as tecnologias, suas versões declaradas, configurações e aplicação no projeto, sem confundir código com testes executados:

- [Inventário de arquivos versionados, tamanhos e SHAs](docs/INVENTARIO_ARQUIVOS_MAIN.md) — mapa da árvore Git.
- [Tecnologias e versões — Docker, Python e todos os lockfiles npm](docs/VERSOES_DEPENDENCIAS_MAIN.md) — imagens, pacotes diretos/transitivos e ferramentas CI.
- [Mapa de todos os componentes e configurações](docs/MAPA_COMPONENTES_CONFIGURACOES_MAIN.md) — serviços, portas, redes, volumes, envs, security overlay, fluxos e modos.
- [Todas as rotas HTTP, integrações e tabelas SQL](docs/API_FLUXOS_DADOS_MAIN.md) — API e armazenamento.
- [Catálogo de módulos de aplicação, arquivo por arquivo](docs/CATALOGO_MODULOS_APLICACAO_MAIN.md) — backend, frontend, mobile, legacy e automação.
- [Grafana, Prometheus, Loki, Alloy, Zabbix e MITRE detalhados](docs/OBSERVABILIDADE_DETALHADA_MAIN.md) — dashboards, queries, alertas e templates.
- [CI, testes e operação](docs/CI_TESTES_OPERACAO_MAIN.md) — scripts e implicações operacionais.
- [Auditoria, lacunas e evidências pendentes](docs/AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16.md) — separa verificado no Git de runtime.
- [Instalação HTTPS em outro computador / outras branches](docs/INSTALL_HTTPS_NEW_PC.md).

> **Aviso de escopo:** este catálogo documenta a configuração e o código declarados na `main`; não prova que toda a aplicação foi executada, que cada pacote está instalado naquele exato patch ou que a CI do commit está verde. Não publique dados reais nem execute comandos de destruição dos volumes.

## Cadastro com verificação obrigatória de e-mail

O fluxo de cadastro local na `main` exige **código OTP de seis dígitos enviado por SMTP** antes de criar conta/JWT. O telefone pode ser informado para validação sintática E.164, **sem confirmação SMS nesta etapa**. Consulte o [guia de configuração SMTP, APIs e testes](docs/EMAIL_VERIFICATION_SMTP.md). O administrador precisa fornecer um SMTP real em `infra/.env`; sem SMTP o cadastro é recusado com HTTP 503 e **não há bypass de verificação pela rota antiga**.

## Manual operacional e documentação por serviço

A estrutura de documentação da `main` também é organizada diretamente nas pastas de cada tecnologia, além dos catálogos gerais:

- **[Runbooks operacionais](docs/runbooks/README.md)** — 12 procedimentos: operação diária, atualização/rollback, HTTPS, monitoramento, backups, Zabbix, segredos, mobile, testes e versões.
- **[Playbooks de falhas e incidentes](docs/playbooks/README.md)** — 12 diagnósticos com contenção, recuperação proporcional e validação.
- **[Apps: índice técnico por módulo](apps/README.md)** — frontend, 3 APIs, serviços de borda, mobile, autoscaler, geração de carga e código legado.
- **[Logging](logging/README.md)** — [Alloy](logging/alloy/README.md) e [Loki](logging/loki/README.md), com configuração de ingestão, labels, LogQL, retenção e segurança.
- **[Monitoramento](monitoring/README.md)** — [Prometheus](monitoring/prometheus/README.md), [Alertmanager](monitoring/alertmanager/README.md), [Grafana](monitoring/grafana/README.md), [Zabbix](monitoring/zabbix/README.md) e [MITRE](monitoring/mitre/README.md).
- **[Infraestrutura Docker](infra/README.md)** e **[MariaDB](db/mariadb/README.md)** — arquivos de configuração, redes, volumes, segredos, init scripts e migrations.

Para procurar um problema, comece pelo **playbook do sintoma**. Para executar uma rotina segura, comece pelo **runbook da atividade**. Os documentos não autorizam apagar volumes nem comprovam homologação de produção.

### Acessos diretos aos diretórios operacionais

[Runbooks](docs/runbooks/README.md) · [Playbooks](docs/playbooks/README.md) · [Infra Docker](infra/README.md) · [Bancos](db/README.md) · [Scripts](scripts/README.md) · [Kubernetes de referência](k8s/README.md) · [Exporters do host e Docker](monitoring/exporters/README.md) · [CI/Dependabot](.github/README.md) · [Evidências](evidence/README.md).

## Acesso web HTTPS atual (laboratório Debian)

**URL:** `https://cjbank.com` (mapeamento **local** de `/etc/hosts` para `127.0.0.1:443`; não é domínio registrado ou publicação na Internet).

**Instalando no Kali/Debian em um PC novo ou em uma branch antiga?** Comece pelo [guia de instalação e diagnóstico por branch](docs/INSTALL_HTTPS_NEW_PC.md). A `main` possui os scripts HTTPS; `feat/cj-motion-system-2026-11-13` não os possui por padrão e precisa integrar também o firewall na porta interna `8082`. Não aplique `git pull origin main` sobre uma branch de feature com alterações locais e não apague volumes.

```bash
cd ~/Projects/CJ-PROJECT
git status -sb
git pull --ff-only origin main
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh
curl --noproxy '*' -I https://cjbank.com
```

**Resultado comprovado pelo operador em 14/11/2026:** `openssl verify -verify_hostname cjbank.com` retornou OK; `curl` sem desativar validação TLS retornou **HTTP 200** para o frontend, login e health checks Auth, Accounts e Payments. **Ainda não comprovado neste ciclo:** login e dashboard interativos em Firefox no domínio novo, OAuth, mobile/NFC, produção. Firefox pode precisar ser reiniciado após instalar confiança na CA. O script preserva os volumes e a CA existentes. Veja o [guia completo](docs/HTTPS_LOCAL_CJBANK.md).

## Índice
- [Visão geral](#visão-geral)
- [Estado atual da implementação](#estado-atual-da-implementação)
- [Estado de validação registrado](#estado-de-validação-registrado-29102026)
- [Arquitetura e fluxo de requisições](#arquitetura-e-fluxo-de-requisições)
- [Redes internas e comunicação entre containers](#redes-internas-e-comunicação-entre-containers)
- [Serviços e portas](#serviços-e-portas)
- [Rotas do firewall e do API Gateway](#rotas-do-firewall-e-do-api-gateway)
- [Funcionalidades do banco fictício](#funcionalidades-do-banco-fictício)
- [Instalação e primeiro start](#instalação-e-primeiro-start)
- [Configuração de variáveis e Google OAuth](#configuração-de-variáveis-e-google-oauth)
- [Banco de dados e migrações](#banco-de-dados-e-migrações)
- [Observabilidade](#observabilidade)
- [Zabbix: monitoramento do MariaDB](#zabbix-monitoramento-do-mariadb)
- [Testes e CI](#testes-e-ci)
- [Validador extremo local](#validador-extremo-local)
- [Operação e diagnóstico](#operação-e-diagnóstico)
- [Segurança: controles e limites](#segurança-controles-e-limites)
- [Kubernetes](#kubernetes)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Limitações e próximos passos](#limitações-e-próximos-passos)

## Visão geral

O projeto divide responsabilidades em serviços pequenos e com contratos HTTP explícitos:

- **Frontend:** interface web servida pelo Node.js/Express. Não contém a lógica financeira.
- **Auth service:** login local, cadastro, OAuth do Google, registro de sessões e histórico de autenticação com JWT revogável por sessão.
- **Accounts API:** saldos, perfil, extrato, transferências, chaves Pix, MFA TOTP, verificação de telefone, sessões/revogação, histórico de acessos e transferências agendadas. É a única dona do ledger de transações e da tabela de chaves.
- **Payments service:** valida um pagamento e o encaminha à Accounts API, que aplica as regras e registra a movimentação no ledger.
- **Firewall HTTP:** filtro Nginx na borda; única entrada HTTP publicada para a aplicação.
- **API Gateway:** Nginx interno que roteia caminhos, resolve nomes via DNS do Docker e distribui tráfego entre réplicas.
- **MariaDB 11.4:** persistência das contas, usuários, chaves e transações fictícias.
- **Observabilidade:** Prometheus, Grafana, Alertmanager, cAdvisor, node-exporter, Loki e Alloy; Zabbix coleta métricas específicas do MariaDB usando o template MySQL/MariaDB oficial.
- **Load generator:** cria tráfego sintético para demonstrar métricas e dashboards.
- **Autoscaler opcional:** lê métricas do Prometheus e ajusta o número de réplicas pelo Docker Engine.

### Estado atual da implementação

Esta versão reúne a aplicação de demonstração, os controles de rede, os testes automatizados e a stack de observabilidade, com as funcionalidades de conta e segurança integradas ao MariaDB. Os pontos importantes da versão atual são:

- **Aplicação:** frontend Node.js/Express, serviços Python para autenticação, contas e pagamentos, MariaDB 11.4, firewall Nginx e dois gateways (principal e standby manual).
- **Redes:** seis redes Compose com sub-redes declaradas; `data_net` e `zabbix_net` são internas. O MariaDB transacional continua sendo uma instância única.
- **Métricas e alertas:** Prometheus coleta `frontend`, `auth-service`, `accounts-api`, `payments-service`, node-exporter e cAdvisor. As regras cobrem indisponibilidade, falhas de transferências, falhas de login e consumo de CPU.
- **Dashboards e logs:** o dashboard provisionado `Banco Aurora — Visão Geral (v0.1)` consulta Prometheus e Loki. Alloy descobre logs dos containers e os envia ao Loki.
- **MariaDB no Zabbix:** Zabbix Agent 2 monitora o MariaDB transacional pelo template oficial `MySQL by Zabbix agent 2`. O histórico/configuração do Zabbix permanece em um PostgreSQL separado. O datasource Zabbix é provisionado no Grafana. **Não há dashboard Zabbix dedicado provisionado.**
- **Documentação:** [monitoring/README.md](monitoring/README.md) é o guia operacional central; [monitoring/zabbix/README.md](monitoring/zabbix/README.md) detalha o monitoramento do MariaDB.
- **Validação:** `scripts/validate-extreme.sh` agrega testes estáticos, runtime, rede, segurança básica, serviços de observabilidade, Zabbix, testes de backend em ambiente temporário e build de imagens.
- **CI/CD e qualidade:** `.github/workflows/ci.yml` valida os arquivos de workflow, Compose, Nginx, Alloy, YAML, JavaScript e Shell; executa testes de backend contra MariaDB efêmero, testes mobile e integração de frontend; faz smoke tests de rede/observabilidade; constrói separadamente as três imagens backend e audita dependências Python e mobile. Os jobs usam a imagem explícita `ubuntu-24.04`. Dependabot monitora semanalmente dependências Python, npm e GitHub Actions. Isso é CI (validação/build), não deploy automático em produção.

Essa stack é para laboratório acadêmico. Pix, clientes e pagamentos são simulados; não há conexão com sistemas de pagamento reais. Alertmanager não possui destino externo de notificação configurado, o banco não tem replicação/failover automático e o autoscaler permanece opcional por exigir acesso privilegiado ao Docker Engine.

## Estado de validação registrado (29/10/2026)

Esta seção registra resultados locais observados durante a integração publicada na `main`, commit `9c98c6ad8d6e8c1d7290dcdcd26d89661c402129`. Os números descrevem aquela execução, não garantem o resultado em outro host/commit e não substituem o status do GitHub Actions.

| Verificação | Resultado registrado |
|---|---|
| Suíte backend com MariaDB temporário | common: 75 passed / 2 skipped; auth-service: 121 passed; accounts-api: 140 passed; payments-service: 32 passed |
| Preflight MariaDB | Driver `asyncmy` conectou e executou `SELECT 1` |
| Firewall | `scripts/test-firewall.sh`: passou |
| Redes e comunicação | `scripts/test-network.sh`: passou; IPAM, isolamento, DNS, HTTP, rotas e targets Prometheus |
| Validador extremo | 24 PASS, 0 FAIL, 0 WARN, 2 SKIP |
| Roteiro E2E complementar | 59 PASS, 0 FAIL |

Os dois SKIP do validador extremo foram a análise de JSX de `apps/mobile/App.js` (o `node --check` do host não interpreta JSX sem Expo/Babel) e Ruff ausente no host. As warnings do pytest nos serviços auth, accounts e payments não foram falhas de teste.

O roteiro E2E complementar percorreu páginas/recursos HTTP, autenticação, persistência em MariaDB, transferências entre contas temporárias, idempotência, ledger, comprovantes, rejeição de pagamento por saldo insuficiente, Pix e rejeição de token inválido. Foram usados dados temporários, sem movimentar saldo seed.

Veja [docs/validation-2026-10-29.md](docs/validation-2026-10-29.md) para escopo e limitações. Consulte **Actions** no GitHub para o resultado real de cada execução de CI; a existência do workflow não prova que um commit passou.

## Arquitetura e fluxo de requisições

O diagrama abaixo mostra o **modo HTTP base histórico**; no modo atual de domínio local, acrescente o salto **Firefox → HTTPS `cjbank.com:443` → `tls-edge` → `firewall:8082`**, mantendo os mesmos serviços internos. Veja [diagrama atualizado e validações](docs/HTTPS_LOCAL_CJBANK.md).

~~~text
Navegador
   |
   | http://localhost:8080
   v
Firewall HTTP (Nginx)
   |
   v
API Gateway (Nginx)
   |--------------------|--------------------|--------------------|
   v                    v                    v                    v
Frontend            Auth service        Accounts API        Payments service
                       |                    ^                    |
                       |                    |                    |
                       +--------------------+                    |
                                            <--------------------+
                              MariaDB (db)
~~~

O gateway encaminha caminhos conhecidos para a API responsável. A API de pagamentos chama a Accounts API pela rede interna; ela não mantém um segundo ledger. As APIs de autenticação e contas conectam-se ao MariaDB usando o usuário de runtime de privilégio reduzido, chamado bank_app.

As duas instâncias do gateway usam a mesma configuração. A porta 8080 do firewall encaminha para o gateway principal; a porta 8090 encaminha para o gateway standby. A segunda porta é uma alternativa manual para testes, **não é failover automático**.

O Nginx do gateway consulta o DNS embutido do Docker (127.0.0.11) com validade de 10 segundos e usa proxy_pass com variável para evitar congelar a lista de IPs de réplicas no início. Isso permite descobrir réplicas quando o DNS do Docker as anuncia. A CI valida a sintaxe Nginx e também testa as rotas públicas e a conectividade por rede.

## Redes internas e comunicação entre containers

A aplicação usa seis redes Docker com propósitos diferentes. Um container só resolve os nomes dos serviços conectados à(s) mesma(s) rede(s); isso é intencional — não queremos acesso irrestrito de todos os containers a todos os outros.

| Rede | Sub-rede IPv4 | Gateway da bridge | Tipo e participantes principais |
|---|---|---|---|
| `edge_net` | `172.30.10.0/24` | `172.30.10.1` | `bridge`: firewall, gateway e gateway-standby; entrada HTTP isolada. |
| `client_net` | `172.30.20.0/24` | `172.30.20.1` | `bridge` com `internal: true`: firewall e load-generator; sem saída direta para outras redes/Internet. |
| `bank_net` | `172.30.30.0/24` | `172.30.30.1` | `bridge`: gateways, frontend, APIs, Prometheus e autoscaler; não inclui MariaDB. |
| `observability_net` | `172.30.40.0/24` | `172.30.40.1` | `bridge`: Prometheus, Alertmanager, exporters, Grafana, Loki, Alloy, `zabbix-web` (API para o Grafana) e autoscaler. |
| `data_net` | `172.30.50.0/24` | `172.30.50.1` | `bridge` com `internal: true`: MariaDB, auth-service, accounts-api e agente Zabbix de leitura. |
| `zabbix_net` | `172.30.60.0/24` | `172.30.60.1` | `bridge` com `internal: true`: banco próprio do Zabbix, server, web, agente e bootstrap. A interface web também participa de `observability_net`. |

**DNS e atribuição de IP:** o Docker Embedded DNS atende em `127.0.0.11` dentro dos containers conectados às redes. Os serviços são encontrados por nomes estáveis do Compose — por exemplo, `gateway`, `accounts-api`, `payments-service` e `db` — e não por IP individual. Os IPs dos containers são atribuídos dinamicamente dentro dos CIDRs registrados; isso permite escalar réplicas sem endereços fixos conflitantes. O Nginx do API Gateway já consulta `127.0.0.11` com validade de 10 segundos. Os gateways listados acima são os gateways IP das bridges Docker, não o serviço Nginx chamado API Gateway.

**Isolamento do banco:** MariaDB não compartilha `bank_net` com o gateway e o serviço de pagamentos; fica em `data_net`, uma rede interna. `auth-service` e `accounts-api` acessam o banco para operações de negócio. O `zabbix-agent2` participa de `data_net` para consultar métricas do MariaDB com o usuário `zbx_monitor`, limitado aos privilégios de monitoramento; o Zabbix Server não recebe acesso direto a `data_net`. O banco de histórico/configuração do Zabbix continua sendo um PostgreSQL separado em `zabbix_net`. A porta de depuração `127.0.0.1:3307` é publicada somente no loopback do host; não é uma porta pública da LAN. Prometheus participa de `bank_net` e `observability_net`; o autoscaler também precisa das duas para consultar métricas. O firewall participa de `edge_net` e `client_net` para separar o tráfego do navegador do tráfego sintético. Se algum CIDR conflitar com a rede local, VPN ou outra rede Docker da máquina, altere o bloco em `infra/docker-compose.yml` e a expectativa em `scripts/test-network.sh`.
### Matriz dos principais fluxos

| Origem | Destino | Protocolo/porta interna | Finalidade |
|---|---|---|---|
| Navegador/host | firewall | HTTP :80 (host :8080) | Única entrada principal da aplicação. |
| Load generator | firewall | HTTP :80 | Gerar tráfego sintético sem contornar a borda. |
| Firewall | gateway | HTTP :80 | Roteamento principal. |
| Firewall | gateway-standby | HTTP :80, recebido na porta interna 8081 do firewall | Alternativa manual, exposta localmente em :8090. |
| Gateway | frontend | HTTP :3000 | Entregar HTML, CSS, JavaScript e assets. |
| Gateway | auth-service | HTTP :3000 | Login, cadastro e OAuth. |
| Gateway | accounts-api | HTTP :3000 | Contas, extrato, transferências e Pix. |
| Gateway | payments-service | HTTP :3000 | Pagamento de contas. |
| Payments service | accounts-api | HTTP :3000 | Aplicar pagamento no ledger oficial do projeto. |
| Auth service / Accounts API | db | MariaDB :3306 | Persistência; as próprias rotas /health verificam conexão com o banco. |
| Prometheus | frontend / APIs | HTTP :3000, rota /metrics | Métricas da aplicação. |
| Prometheus | node-exporter / cAdvisor | HTTP :9100 / :8080 | Métricas de host e containers. |
| Prometheus | Alertmanager | HTTP :9093 | Publicação de alertas. |
| Grafana | Prometheus / Loki | HTTP :9090 / :3100 | Consultas de métricas e logs. |
| Alloy | Loki | HTTP :3100 | Enviar logs coletados dos containers. |
| Zabbix Server | Zabbix Agent 2 | TCP :10050 (rede interna) | Consultar métricas de MariaDB pelo template oficial MySQL/MariaDB. |
| Zabbix Agent 2 | MariaDB `db` | TCP :3306 (somente `data_net`) | Consultas de monitoramento com o usuário de leitura `zbx_monitor`. |
| Grafana | Zabbix Web/API | HTTP :8080 (rede interna) | Fonte de dados Zabbix; credencial `grafana_reader` com permissões de leitura. |
| Autoscaler | Prometheus | HTTP :9090 | Calcular escala usando tráfego observado. |

**Como verificar de verdade:** com a stack ligada, execute **bash scripts/test-network.sh** na raiz do repositório. O script identifica os nomes de rede criados pelo Compose, inicia probes temporários em cada rede e verifica serviços por DNS interno. Também confirma que o firewall responde em client_net, mas que o gateway não fica diretamente acessível dessa rede; testa as rotas pelo firewall e aguarda os alvos do Prometheus ficarem saudáveis. A CI executa os mesmos testes no GitHub Actions.

## Serviços e portas

No modo local, as portas publicadas são vinculadas a 127.0.0.1. **No overlay HTTPS atual**, a aplicação entra em `https://cjbank.com` na porta 443 pelo serviço `tls-edge` e as portas HTTP 8080/8090 do firewall **não são publicadas no host**. As linhas 8080/8090 abaixo são do Compose base sem overlay HTTPS; monitoramento e outras portas locais seguem conforme a configuração.

| Serviço | URL/porta no host | Porta interna | Observações |
|---|---|---|---|
| CJ Bank Web (HTTPS local) | https://cjbank.com (127.0.0.1:443) | tls-edge :443 → firewall :8082 → gateway | Entrada recomendada com overlay HTTPS e `up-cjbank-local.sh`. |
| Firewall + gateway principal (modo base) | http://localhost:8080 | firewall :80 → gateway :80 | Apenas Compose base sem overlay HTTPS. |
| Firewall + gateway standby (modo base) | http://localhost:8090 | firewall :8081 → gateway-standby :80 | Alternativa manual, não publicada pelo overlay HTTPS. |
| Grafana | http://localhost:3001 | :3000 | Usuário/senha definidos em infra/.env. |
| Prometheus | http://localhost:9090 | :9090 | Use /targets para conferir os alvos coletados. |
| Alertmanager | http://localhost:9093 | :9093 | Estado dos alertas. |
| cAdvisor | http://localhost:18080 | :8080 | Métricas dos containers; a porta 8081 do host fica reservada ao Expo Mobile. |
| node-exporter | http://localhost:9100 | :9100 | Métricas do host. |
| Zabbix Web | http://127.0.0.1:8082 | :8080 | Interface web; acesso local, login Admin com senha definida em infra/.env. |
| Loki | http://localhost:3100 | :3100 | Backend de logs. |
| MariaDB para depuração | localhost:3307 | :3306 | Acesso local; APIs usam a rede interna e não a porta publicada. |
| Frontend / APIs / gateways internos | Sem porta HTTP própria no host | :3000 / :80 | Acesso por nomes DNS e redes Docker. |
| Alloy | Sem porta publicada | :12345 | Interface interna de prontidão/diagnóstico; coleta logs Docker e envia-os ao Loki. |

Volumes persistentes do Compose: `mariadb_data`, `prometheus_data`, `grafana_data`, `loki_data`, `alloy_data` e `zabbix_db_data`. Reiniciar os containers não limpa os dados. O comando **docker compose down -v** remove os volumes e apaga os dados persistidos.

## Rotas do firewall e do API Gateway

O firewall executa primeiro os controles HTTP de borda (métodos permitidos, limite de corpo, rate limit, conexões e bloqueio de recursos sensíveis). Em seguida, encaminha a requisição para o gateway. **Não chame as APIs pelo nome do container a partir do navegador**: use caminhos `/api/...` na **mesma origem** (`https://cjbank.com` no modo HTTPS); porta 8080 somente no Compose base sem overlay.

| Caminho público | Método | Serviço interno | Caminho recebido pelo serviço |
|---|---|---|---|
| / | GET | frontend:3000 | / |
| /api/auth/health | GET | auth-service:3000 | /health |
| /api/auth/login | POST | auth-service:3000 | /login |
| /api/auth/signup | POST | auth-service:3000 | /signup |
| /api/auth/google | GET | auth-service:3000 | /google |
| /api/auth/google/callback | GET | auth-service:3000 | /google/callback |
| /api/accounts/health | GET | accounts-api:3000 | /health |
| /api/accounts/balance/me | GET | accounts-api:3000 | /balance/me |
| /api/accounts/me | GET | accounts-api:3000 | /me |
| /api/accounts/transactions | GET | accounts-api:3000 | /transactions |
| /api/accounts/transactions/{id} | GET | accounts-api:3000 | /transactions/{id} |
| /api/accounts/lookup/{identifier} | GET | accounts-api:3000 | /lookup/{identifier} |
| /api/accounts/transfers | POST | accounts-api:3000 | /transfers |
| /api/payments/health | GET | payments-service:3000 | /health |
| /api/payments/create | POST | payments-service:3000 | /create |
| /api/pix/keys | GET/POST | accounts-api:3000 | /pix/keys |
| /api/pix/keys/{id} | DELETE | accounts-api:3000 | /pix/keys/{id} |
| /api/pix/transfers | POST | accounts-api:3000 | /pix/transfers |

### Regras de roteamento

- O gateway remove o prefixo /api/auth/ antes de enviar a solicitação ao auth-service.
- O gateway remove /api/accounts/ antes de encaminhar para a Accounts API.
- O gateway remove /api/payments/ antes de encaminhar para o serviço de pagamentos.
- Para Pix, remove /api e preserva o prefixo /pix: /api/pix/keys vira /pix/keys na Accounts API. Não existe um microserviço Pix separado para evitar duplicar o dono das chaves e do ledger.
- Qualquer rota /api/ não mapeada retorna 404 no gateway; não deve cair silenciosamente na página inicial do frontend.
- /metrics e as rotas públicas de métricas por serviço são negadas no firewall e no gateway. /docs, /redoc, /openapi.json e caminhos de arquivos sensíveis também não são publicados.
- O teste de rota /api/pix/keys sem JWT deve retornar 401, sinalizando que o pedido chegou à API protegida; não deve retornar 404 ou 502.
- O gateway escuta apenas dentro das redes Docker. A configuração não publica diretamente portas do gateway, frontend ou APIs no host.

### Pix (API backend-only)

Todas as operações Pix exigem Authorization: Bearer <JWT>:

- GET /api/pix/keys lista as chaves do usuário autenticado.
- POST /api/pix/keys recebe {"keyType":"cpf"}, {"keyType":"email"}, {"keyType":"random"} ou {"keyType":"phone"}. O CPF vem do cadastro; o e-mail exige confirmação do Google; o telefone exige verificação prévia por SMS; a chave aleatória é gerada no servidor.
- DELETE /api/pix/keys/{id} remove apenas a chave pertencente à própria conta.
- POST /api/pix/transfers recebe {"pixKey":"chave cadastrada","amountCents":100} e o cabeçalho Idempotency-Key. O saldo e a transação são registrados pela mesma lógica atômica de transferências.
- CPF é normalizado para dígitos. A chave email depende de email_verified=true. A API impede cadastro de chaves para contas inativas e não aceita que o cliente escolha livremente a chave aleatória.

O perfil web oferece gerenciamento de chaves Pix. A chave por telefone só é válida após verificação por SMS. Consulte também docs/pix-api.md.

## Funcionalidades do banco fictício

- Login local e cadastro de cliente com senha protegida por bcrypt.
- Login opcional com Google OAuth 2.0 (Authorization Code), state assinado e vinculado a cookie seguro para reduzir CSRF.
- Saldo, perfil, extrato com paginação/filtro, consulta de destinatário e comprovante.
- Transferência e pagamento com validação, transação SQL e idempotência para evitar débitos duplicados em repetição da mesma operação.
- Chaves Pix de CPF, e-mail verificado ou tipo aleatório; transferências Pix pelo ledger interno.
- Contas bloqueadas não enviam nem recebem transferências. A tentativa recusada fica visível ao iniciador, sem revelar informações indevidas ao destinatário.
- Dados sintéticos e gerador de carga para produzir séries de métricas.

Clientes de demonstração: cliente1 a cliente5, senha teste123. Troque/rotacione essas credenciais antes de qualquer demonstração compartilhada e nunca use dados pessoais ou senhas reais.

> **Guia consolidado de execução e histórico (03/11/2026):** [baixar, configurar, subir e testar toda a stack](docs/INSTALLATION_AND_TEST_HISTORY.md), incluindo três dashboards Grafana e validação via API. A modernização do frontend ficou para uma fase futura, com [22 referências de interface catalogadas (8 WEB + 14 MOBILE)](docs/FRONTEND_REDESIGN_REFERENCES.md) e [histórico de decisões](docs/PROJECT_DECISIONS_HISTORY.md).

## Configuração de variáveis e Google OAuth

O arquivo de referência é infra/.env.example. O Compose interrompe a inicialização quando os segredos obrigatórios estão vazios.

| Variável | Obrigatória? | Uso |
|---|---|---|
| MARIADB_ROOT_PASSWORD | Sim | Senha da conta administrativa `root` no MariaDB. |
| MARIADB_DATABASE | Sim, tem valor padrão | Nome do banco transacional MariaDB. |
| DB_APP_PASSWORD | Sim | Senha hexadecimal do usuário de execução `bank_app`, separado do administrador. |
| JWT_SECRET | Sim | Segredo compartilhado usado para validar tokens; use pelo menos 32 caracteres aleatórios. |
| MFA_ENCRYPTION_KEY | Opcional, recomendado estável | Chave estável para criptografar segredos TOTP no banco; sem ela a aplicação deriva a chave de `JWT_SECRET`. |
| SMS_PROVIDER_URL | Opcional; necessário para verificação de telefone | Endpoint HTTP do provedor para envio do código OTP. |
| SMS_PROVIDER_TOKEN | Opcional junto com SMS_PROVIDER_URL | Token Bearer para autenticar chamadas ao provedor SMS. |
| GRAFANA_ADMIN_USER | Tem valor padrão | Usuário administrador do Grafana. |
| GRAFANA_ADMIN_PASSWORD | Sim | Senha administrativa do Grafana. |
| ZABBIX_DB_PASSWORD | Sim | Senha do banco PostgreSQL exclusivo do Zabbix. |
| ZABBIX_ADMIN_PASSWORD | Sim | Senha administrativa da interface do Zabbix; o bootstrap troca a senha inicial padrão. |
| ZABBIX_GRAFANA_PASSWORD | Sim | Senha do usuário Zabbix `grafana_reader`, com permissões de leitura limitadas aos grupos monitorados. |
| ZABBIX_MARIADB_MONITOR_PASSWORD | Sim | Senha hexadecimal do usuário de monitoramento `zbx_monitor` no MariaDB transacional; use uma senha distinta. |
| GOOGLE_CLIENT_ID | Opcional em conjunto | Identificador do OAuth client do Google. |
| GOOGLE_CLIENT_SECRET | Opcional em conjunto | Segredo do OAuth client. |
| GOOGLE_CALLBACK_URL | Opcional em conjunto | URL de callback autorizada no Google Cloud. |
| PORTAL_BASE_URL | Opcional | URL do portal para redirects OAuth; após `up-cjbank-local.sh`, `https://cjbank.com`. Valor efetivo está em `infra/.env`; integração Google não foi validada no domínio local. |

### Ativar Google OAuth

1. Abra o Google Cloud Console e crie ou escolha um projeto.
2. Configure a tela de consentimento OAuth. Para testes, use o modo de teste e adicione os e-mails autorizados.
3. Crie uma credencial OAuth do tipo aplicativo Web.
4. Se decidir configurar Google OAuth, use no provedor o callback efetivo definido em `infra/.env`; no laboratório HTTPS atual é `https://cjbank.com/api/auth/google/callback`. **A CA privada e o domínio mapeado apenas localmente podem não atender às exigências do provedor**, então OAuth não foi validado; use domínio sob seu controle e CA pública quando necessário.
5. Copie o Client ID, Client Secret e callback para infra/.env e reinicie os serviços.

O botão Google só fica ativo quando as variáveis necessárias estão configuradas. Sem credenciais, o fluxo Google responde 501 de forma controlada; o login local e o cadastro permanecem disponíveis. O serviço só confia em e-mail confirmado pelo Google para transformá-lo em chave Pix.

Para uma URL diferente de localhost, a callback cadastrada no Google, GOOGLE_CALLBACK_URL e PORTAL_BASE_URL precisam ser coerentes. HTTPS, domínio real e proxy confiável precisam ser configurados antes de expor o sistema remotamente.

## App móvel Expo

A branch de desenvolvimento móvel adiciona `apps/mobile`, um app React Native/Expo executado em um container Node separado, com login/cadastro, saldo, cartões virtuais demonstrativos, histórico, transferências, Pix e fluxo NFC NDEF de pagamento demonstrativo.

Configure `EXPO_PUBLIC_API_URL` com o IP LAN do computador que executa o Docker e `API_BIND_ADDRESS` com esse mesmo IP, mantendo o endpoint restrito à rede privada. O exemplo está em `apps/mobile/README.md`. Depois, a partir da raiz:

~~~bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build
sudo docker compose --profile mobile --env-file infra/.env -f infra/docker-compose.yml up -d --build mobile
sudo docker compose --profile mobile --env-file infra/.env -f infra/docker-compose.yml logs -f mobile
~~~

O terminal do container mostra o QR code do Expo. Por padrão o serviço usa a rede LAN; para usar o túnel autenticado do Expo SDK 58, configure `EXPO_TOKEN` em `infra/.env` (nunca versione o token). O app integra-se ao backend fictício e não movimenta dinheiro real. Etiquetas NDEF são dados não confiáveis e não assinados: o app valida o formato e o destino e pede confirmação antes de registrar uma operação no ledger de demonstração. Para testar no navegador do próprio computador, mantenha o backend iniciado e use `sudo docker compose --profile mobile --env-file infra/.env -f infra/docker-compose.yml run --rm --no-deps --service-ports -e BROWSER=none -e EXPO_PUBLIC_API_URL=http://127.0.0.1:8080 mobile npm run start:web`; abra `http://127.0.0.1:8081`. A API libera CORS somente para as origens locais `localhost:8081` e `127.0.0.1:8081`. Para NFC nativo, gere e instale um development build Android/iOS conforme `apps/mobile/README.md`; o Expo Go não inclui o módulo NFC. O recurso não implementa EMV, tokenização de carteira, secure element ou homologação de adquirente.

## Banco de dados e migrações

A definição e os dados iniciais ficam em `db/mariadb`. Entre as entidades estão clientes, usuários, contas, transações, chaves Pix e cartões virtuais de demonstração. O banco transacional usa MariaDB 11.4; o aplicativo conecta como `bank_app`, não como `root`.

- **Volume novo:** os scripts em `db/mariadb` são aplicados automaticamente na primeira inicialização do volume MariaDB.
- **Volume MariaDB existente:** os scripts de bootstrap não são executados automaticamente outra vez. Faça backup antes de usar `bash scripts/migrate-db.sh`: o script reaplica `001_schema.sql` e os scripts de permissões `002_app_role.sh` e `003_zabbix_monitor.sh`. `CREATE TABLE IF NOT EXISTS` e `INSERT IGNORE` criam objetos/linhas de seed ausentes, mas não alteram tabelas já existentes nem convertem ou importam dados PostgreSQL. Para preservar dados de outro mecanismo, prepare e valide uma migração de dados separada.
- **Credenciais e volume:** mudanças nas variáveis de ambiente não alteram automaticamente senhas já armazenadas no volume. O bootstrap de MariaDB roda apenas na primeira inicialização do volume.
- **Healthcheck:** o serviço `db` testa uma conexão real do usuário `bank_app`. Se falhar, não apague o volume como primeiro passo; confirme se o volume foi inicializado com os segredos atuais.

Nunca rode a suíte de integração no banco de demonstração: os testes executam operações financeiras fictícias e criam registros. Use o MariaDB descartável definido em `infra/docker-compose.test.yml`.

## Observabilidade

A stack de monitoramento é documentada de ponta a ponta em [monitoring/README.md](monitoring/README.md). O guia central descreve Prometheus, Grafana, Alertmanager, cAdvisor, node-exporter, Alloy/Loki, Zabbix, métricas, dashboard, alertas, autoscaler, portas, testes, troubleshooting e limites de segurança.

Resumo:
- Prometheus coleta as métricas instrumentadas da aplicação e métricas de host/containers.
- Grafana provisiona automaticamente quatro dashboards (Visão Geral, Disponibilidade dos Serviços, Transações Bancárias e Segurança Pós-Quântica) na pasta Banco Aurora e os datasources Prometheus, Loki e Zabbix; basta iniciar o Compose.
- Alertmanager recebe alertas do Prometheus, mas não há canal de notificação externo configurado.
- Alloy descobre logs de containers Docker e os encaminha ao Loki.
- Zabbix complementa o monitoramento do MariaDB com o template oficial MySQL by Zabbix agent 2.
- O autoscaler é opcional e exige acesso privilegiado ao Docker socket; veja o guia dedicado antes de ativá-lo.

## Zabbix: monitoramento do MariaDB

A integração do Zabbix é detalhada em [monitoring/zabbix/README.md](monitoring/zabbix/README.md). O host Banco Aurora - MariaDB usa o template oficial MySQL by Zabbix agent 2, e o Grafana possui o datasource Zabbix provisionado. O dashboard geral atual usa Prometheus e Loki; **não há um dashboard Zabbix dedicado provisionado**.

## Testes e CI

### Testes de backend

A suíte Python cobre testes unitários e de integração: autenticação, validação, JWT, OAuth, transferências, idempotência, pagamentos, Pix, isolamento de dados, concorrência, atomicidade e cenários contra MariaDB real.

Execute contra um MariaDB descartável:

~~~bash
docker compose -f infra/docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from backend-tests
docker compose -f infra/docker-compose.test.yml down -v
~~~

A primeira linha retorna o resultado da suíte; a segunda remove os containers e os volumes temporários. Nunca substitua o banco de teste pelo banco de demonstração.

Para desenvolvimento local, a partir de apps/backend, instale requirements-test.txt e execute run-tests.sh com DB_* configuradas para um banco de teste. Sem essas variáveis, os testes que exigem banco são pulados; os unitários continuam rodando.

### Testes da stack

Com a aplicação principal em execução e o arquivo infra/.env configurado:

- bash scripts/test-firewall.sh valida health do firewall, frontend, bloqueios de rotas internas/arquivos sensíveis e rejeição de TRACE.
- bash scripts/test-network.sh valida o DNS e HTTP de cada rede, o acesso dos clientes apenas através do firewall, rotas de auth/accounts/payments/Pix e alvos saudáveis no Prometheus.

O workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) roda em pushes e pull requests direcionados à `main`. Ele valida a configuração Compose, sintaxe do Nginx e Alloy, testes do backend com MariaDB temporário, sintaxe de JavaScript/Shell/Python, lint Ruff, arquivos YAML, sobe a stack de smoke test, executa os testes de firewall e rede e confirma que o datasource Zabbix está saudável no Grafana. Consulte a aba **Actions** e confira o status da execução do commit em questão: uma execução ainda em andamento não deve ser tratada como sucesso.

### Validação ponta a ponta (frontend → backend → MariaDB)

Com a stack principal em execução e `infra/.env` configurado:

```bash
bash scripts/validate-e2e.sh
```

O script verifica entrega HTTP das páginas e recursos locais, health/roteamento, cadastro e login de usuário temporário, persistência direta no MariaDB, preservação do IP real entre firewall e gateway (incluindo rejeição de X-Real-IP forjado), recusa de pagamento por saldo insuficiente, CRUD de chave Pix e rejeição de JWT inválido. Ao terminar, remove somente os registros relacionados ao usuário E2E criado. Não usa clientes seed, não executa migrações e não chama `down`, `down -v`, `prune` nem reinicia a stack.

Requisitos: Docker/Compose, `curl`, Python 3, `infra/.env` e aplicação iniciada. Esse script não substitui teste automatizado de navegador, aparelho móvel físico ou o caminho de pagamento bem-sucedido. Consulte [docs/validation-2026-10-29.md](docs/validation-2026-10-29.md).

## Validador extremo local

O script `scripts/validate-extreme.sh` concentra verificações locais da stack sem apagar volumes persistentes nem reiniciar os serviços da aplicação. Execute-o na raiz do clone com o arquivo `infra/.env` configurado:

~~~bash
cd ~/Projects/CJ-PROJECT
bash scripts/validate-extreme.sh
~~~

O validador cobre:

- **Repositório e segredos:** estrutura esperada, estado do Git, variáveis obrigatórias, proteção de `infra/.env`, permissões do arquivo e padrões comuns de segredos nos arquivos versionados.
- **Configuração e código:** Compose, sintaxe de Shell/JavaScript/Python, parse YAML quando PyYAML está disponível, Ruff quando instalado, Nginx e Alloy.
- **Runtime e rede:** estado e saúde dos serviços, quantidade mínima esperada de réplicas, bind das portas em loopback, mounts persistentes/read-only, usuários MariaDB, firewall e isolamento/rotas das redes.
- **Observabilidade:** endpoints do Prometheus, estado dos targets, Grafana e seus datasources, Loki, Alertmanager, exporters e API do Zabbix, incluindo host/template e o health do datasource Zabbix.
- **Testes e build:** suíte de backend com banco MariaDB temporário e build das imagens definidas no Compose.

O relatório completo é criado em `/tmp/cj-project-validation-<data-hora>.log`; o terminal apresenta o resumo de `PASS`, `FAIL`, `WARN` e `SKIP`. Ausência de ferramentas opcionais pode fazer algumas verificações serem marcadas como ignoradas.

**Impacto e limites:** o teste de backend cria um projeto Compose isolado e temporário; a etapa de build pode consumir CPU, memória, disco e rede. O validador não recria os containers existentes, não executa migrações no banco de demonstração e não chama `down -v`. Ele é uma bateria de diagnóstico, não um scanner de segurança completo: um resultado limpo não prova ausência de todas as vulnerabilidades nem substitui revisão manual e CI.

## Operação e diagnóstico

Execute comandos de Compose a partir da pasta infra, a menos que o comando mostre outro diretório.

~~~bash
# Estado e portas
docker compose ps
docker compose config --quiet

# Logs de um serviço, ou de vários serviços
docker compose logs -f firewall gateway gateway-standby
docker compose logs -f auth-service accounts-api payments-service
docker compose logs -f db prometheus grafana loki alloy

# Reiniciar apenas um serviço
docker compose restart accounts-api

# Validar as configurações Nginx montadas
docker compose exec firewall nginx -t
docker compose exec gateway nginx -t
docker compose exec gateway-standby nginx -t

# Inspecionar redes e volumes
docker network ls
docker volume ls
~~~

Se algum container estiver reiniciando, comece por docker compose ps e docker compose logs <serviço>. Se o acesso público falhar, verifique na ordem: firewall saudável, gateway saudável, health dos serviços, status do banco e então logs da API. Se a aplicação funciona mas Grafana não apresenta dados, consulte /targets no Prometheus e confirme se os jobs estão UP.

Os testes podem consumir a porta 8080 e recursos de CPU/RAM; pare a stack quando não precisar dela. O load-generator começa a trabalhar automaticamente e gera tráfego sintético contínuo.

## Segurança: controles e limites

### Controles implementados

- Segredos operacionais ficam em infra/.env, ignorado pelo Git. O segredo JWT fraco/vazio é rejeitado.
- O MariaDB separa a conta administrativa `root` do usuário de execução `bank_app`.
- As portas são vinculadas a 127.0.0.1; o gateway, frontend e APIs não publicam portas próprias no host.
- O firewall limita os métodos a GET, HEAD, POST, PUT, DELETE e OPTIONS, corpo HTTP a 100 KiB, autenticação a 5 requisições por segundo por IP (burst 10), outras APIs a 30 por segundo por IP (burst 60) e 40 conexões simultâneas por IP.
- O firewall bloqueia métricas, documentação automática, arquivos de configuração, pastas .git e URLs de dumps/backups. O gateway também bloqueia métricas como defesa em profundidade.
- Cabeçalhos básicos são aplicados, X-Powered-By é removido e logs do proxy não gravam query strings.
- OAuth usa state curto assinado, cookie HttpOnly/SameSite=Lax, comparação do state e validação do ID token.
- Transferências usam transação SQL e idempotency key; o mesmo pedido repetido não deve debitar novamente. As contas de origem/destino são verificadas e bloqueadas quando inativas.
- Sessões são registradas no MariaDB; tokens novos incluem `sid` e APIs verificam se a sessão continua ativa, permitindo revogação por sessão e histórico de acesso.
- MFA transacional usa TOTP com segredo criptografado, impede reutilização do mesmo contador e é exigido em transferências, Pix, pagamentos NFC e agendamentos quando habilitado.
- Transferências agendadas reservam saldo sob lock MariaDB; operações imediatas só consomem saldo não reservado, e cancelamento/falha libera a reserva.
- Verificação de telefone depende de `SMS_PROVIDER_URL`/`SMS_PROVIDER_TOKEN`; sem provedor configurado, o backend retorna erro em vez de fingir que enviou SMS.
- A migração normaliza CPF e sinaliza duplicatas. A chave Pix de e-mail depende de e-mail verificado.
- Documentação detalhada: apps/firewall/README.md e security/README.md.

### Limites relevantes

- O firewall é um filtro HTTP de camada 7; não substitui regras nftables/iptables do host nem NetworkPolicy do Kubernetes.
- HTTP sem TLS é usado porque o alvo é um laboratório local com portas presas a loopback. Não publique isso na Internet sem domínio, HTTPS, certificados, políticas de rede e configuração explícita de proxies confiáveis.
- client_net é interna. As redes compartilham apenas os containers que precisam conversar; isso não é uma promessa de comunicação irrestrita entre qualquer par de serviços.
- MariaDB transacional é uma instância única, sem replicação nem failover automático. O gateway standby é uma via manual, não alta disponibilidade automática.
- O autoscaler exige o socket Docker e deve permanecer desligado quando não for necessário.
- JWT usa HS256 com segredo compartilhado; um ambiente de produção de alto risco exigiria gestão/rotação formal de chaves, controles adicionais de identidade e revisão de segurança.
- Os manifests Kubernetes são uma base de migração, não uma instalação pronta para produção: faltam domínio, TLS, políticas de rede específicas do cluster e validação no cluster de destino.
- O frontend ainda não tem package-lock.json, portanto a instalação de dependências usa as versões declaradas no package.json e suas faixas sem um lockfile versionado.
- O projeto não comprova conformidade regulatória ou certificação; os controles aqui têm finalidade didática.

## Kubernetes

A pasta k8s contém manifests para migrar a arquitetura ao Kubernetes: Deployments/Services, configuração de Ingress e rota separada do Pix para preservar o prefixo correto. O Ingress principal remove os prefixos comuns das APIs e o Ingress Pix reescreve /api/pix/(...) para /pix/(...). Esse recurso de reescrita depende do Ingress Controller compatível com as anotações declaradas.

Antes de aplicar em um cluster real, revise namespace, ingressClassName, política de acesso, secrets, recursos, storage, domínio e TLS; aplique NetworkPolicies adequadas; e teste a rota por rota. Instruções adicionais ficam em docs/kubernetes-migration.md.

## Estrutura do repositório

~~~text
.
├── assets/
│   └── cj-bank-banner.jpg          # Banner do README principal
├── infra/
│   ├── docker-compose.yml          # Stack principal, serviços, redes e volumes
│   ├── docker-compose.test.yml     # MariaDB temporário para testes do backend
│   └── .env.example                # Modelo de configuração sem segredos
├── apps/
│   ├── frontend/                   # Interface Node.js/Express e métricas HTTP
│   ├── firewall/                   # Nginx: regras HTTP da borda
│   ├── gateway/                    # Nginx: roteamento e balanceamento dinâmico
│   ├── backend/
│   │   ├── auth-service/           # Login, cadastro, JWT e OAuth Google
│   │   ├── accounts-api/           # Contas, ledger, transferências e Pix
│   │   └── payments-service/       # Casos de uso de pagamento
│   ├── autoscaler/                 # Escalonamento opcional via Docker Engine
│   └── load-generator/             # Tráfego sintético
├── db/mariadb/                    # Schema, seed e scripts de inicialização MariaDB
├── scripts/
│   ├── migrate-db.sh               # Reaplica bootstrap idempotente; não importa dados PostgreSQL
│   ├── test-firewall.sh            # Testes de segurança da borda HTTP
│   ├── test-network.sh             # DNS, redes, isolamento e rotas
│   ├── validate-e2e.sh             # Fluxo HTTP/frontend/backend/MariaDB com usuário temporário
│   └── validate-extreme.sh         # Auditoria local da stack e relatório
├── monitoring/
│   ├── README.md                   # Manual central de observabilidade
│   ├── prometheus/                 # Scrape jobs e regras de alerta
│   ├── grafana/provisioning/       # Datasources e dashboard geral versionado
│   ├── alertmanager/               # Agrupamento e inibição de alertas
│   └── zabbix/                     # Agent 2, template MariaDB/MySQL e bootstrap
├── logging/
│   ├── alloy/                      # Descoberta e encaminhamento de logs
│   └── loki/                       # Armazenamento/consulta local de logs
├── security/                       # Controles, operação e limitações de segurança
├── k8s/                            # Manifests de evolução para Kubernetes
├── docs/                           # Arquitetura, Pix, incidentes, migrações e evidências
│   └── validation-2026-10-29.md    # Registro das validações locais
├── README.md                       # Entrada principal do projeto
└── .github/workflows/ci.yml        # Pipeline automatizado
~~~


## Limitações e próximos passos

O escopo atual prioriza uma stack local funcional, testes reproduzíveis, observabilidade básica e separação de serviços. Itens para evoluir incluem: TLS e domínio para deployment remoto; NetworkPolicies; revisão final de compatibilidade de contratos; lockfile do frontend; dashboards adicionais para as cinco visões de governança; mais testes de segurança autorizados; e uma estratégia de alta disponibilidade/backup/restore de MariaDB. Integração com sistemas de pagamentos reais exigiria um projeto separado, credenciais e homologação formal — não é parte desta simulação.
