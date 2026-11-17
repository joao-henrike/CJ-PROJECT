# CJ-BANK — instalação em outro computador com domínio local e HTTPS

> Atualizado em 16/11/2026. **Ambiente de laboratório Debian/Kali Linux**; não é procedimento de publicação na Internet. Este documento é um roteiro operacional, não uma comprovação de execução no novo computador.
>
> **Objetivo:** abrir `https://cjbank.com` no Firefox **do mesmo computador onde roda o Docker**, usando `127.0.0.1:443`, CA privada local e o proxy reverso `tls-edge`. O nome `cjbank.com` é somente um mapeamento no `/etc/hosts`; o projeto não registra nem controla esse domínio público.

## Obter o repositório (apenas se ainda não foi clonado)

```bash
mkdir -p ~/Projects
git clone https://github.com/joao-henrike/CJ-PROJECT.git ~/Projects/CJ-PROJECT
cd ~/Projects/CJ-PROJECT
```

O repositório pode exigir autenticação e permissão no GitHub. **Se a pasta já existe e contém sua instalação, não clone novamente por cima dela.** Faça `cd ~/Projects/CJ-PROJECT` e prossiga para a verificação de branch abaixo. O clone padrão inicia na `main`; para usar uma branch de desenvolvimento existente, confira-a com `git branch -a` e faça checkout com segurança, respeitando alterações locais.

## 0. Antes de começar — escolha a branch e preserve os dados

```bash
cd ~/Projects/CJ-PROJECT || exit 1
git remote -v
git branch --show-current
git status -sb
git fetch origin main
git ls-tree -r --name-only origin/main | grep -E 'scripts/(up-cjbank-local|test-cjbank-local|up-https)\.sh'
```

- Se você está na **`main`**, siga a seção **2A**. O HTTPS faz parte da `main`.
- Se está em **`feat/cj-motion-system-2026-11-13`** (ou outra branch antiga que não inclui HTTPS), siga a **2B**. Nessa branch o Compose base publica `8080/8090` e o firewall original não escuta a porta interna `8082`; **copiar apenas os scripts não basta**.
- Antes de qualquer checkout/pull/restore, confira `git status -sb`. Se há alterações não commitadas, **não use `git reset --hard` ou `git clean -fd`**. Um `git pull --ff-only` pode recusar alterações locais; resolva sem descartá-las.
- **Não execute `docker compose down -v` e não apague volumes, `infra/.env` ou `infra/.local-ca`**. O `infra/.env` tem segredos e `infra/.local-ca/ca.key` é uma chave privada.
- O banco de dados de um computador **não é copiado pelo Git**. Uma nova instalação tem dados/volumes próprios; migrar dados reais de laboratório entre PCs exige backup/restauração separados e compatíveis.

## 1. Dependências e arquivos locais

Necessários: Git, Docker Engine em execução, Docker Compose **v2.24+** (para `!override`), `curl`, `openssl`, `ca-certificates`, `sudo` e `libnss3-tools` (importação de CA para Firefox/NSS). No Debian/Kali:

```bash
sudo apt update
sudo apt install -y git curl openssl ca-certificates libnss3-tools
docker --version
docker compose version
sudo docker info >/dev/null && echo "Docker OK"
```

Se `docker compose` não existir ou for anterior a 2.24, instale/atualize Docker Engine e o **Compose Plugin** compatíveis com sua distribuição (consulte a documentação oficial do Docker). Não continue com Compose v1 (`docker-compose`) ou versão que rejeite `!override`. Não use `sudo` ao executar o **script de inicialização**; ele gerencia os privilégios que precisa.

### Criar `infra/.env` completo e gerar todos os segredos (obrigatório)

**Esta etapa deve ser concluída antes de executar `up-cjbank-local.sh`.** O instalador HTTPS **não** copia `.env.example` nem gera as senhas: ele verifica que `infra/.env` já existe. O arquivo modelo `infra/.env.example` deve ser **copiado integralmente**, mantendo comentários, portas, URLs e variáveis opcionais. Não crie um `.env` com somente as senhas.

O procedimento abaixo recupera a geração automática documentada originalmente em [`README.md`](../../README.md) e [`INSTALLATION_AND_TEST_HISTORY.md`](../historico/validacoes/instalacao-e-testes.md). Funciona também se o diretório do clone for `CJ-PROJECT-main-20261116-162123` ou outro nome: execute **de dentro do clone Git**, pois o comando encontra a raiz automaticamente.

```bash
# Executar dentro do clone, como usuário normal
cd "$(git rev-parse --show-toplevel)" || exit 1

test -f infra/.env.example || {
  echo "ERRO: modelo infra/.env.example ausente"
  exit 1
}

# Nunca sobrescrever segredos existentes ou restaurados
previous_umask="$(umask)"
umask 077
if [ ! -f infra/.env ]; then
  cp infra/.env.example infra/.env || exit 1
fi
chmod 600 infra/.env

python3 - <<'PY'
from pathlib import Path
import os
import re
import secrets

path = Path("infra/.env")
keys = (
    "MARIADB_ROOT_PASSWORD",
    "DB_APP_PASSWORD",
    "JWT_SECRET",
    "GRAFANA_ADMIN_PASSWORD",
    "ZABBIX_DB_PASSWORD",
    "ZABBIX_ADMIN_PASSWORD",
    "ZABBIX_GRAFANA_PASSWORD",
    "ZABBIX_MARIADB_MONITOR_PASSWORD",
    "MFA_ENCRYPTION_KEY",
)

# Nome diferente por pasta de clone; só substitui o default de exemplo.
project = "cjbank-" + re.sub(r"[^a-z0-9_-]", "-", Path.cwd().name.lower())
lines = path.read_text(encoding="utf-8").splitlines()
result, seen = [], set()

for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        if key in seen:
            raise SystemExit(f"ERRO: chave duplicada no .env: {key}")
        seen.add(key)
        if key in keys and not value.strip():
            line = f"{key}={secrets.token_hex(32)}"
        elif key == "COMPOSE_PROJECT_NAME" and value.strip() in ("", "cj-project"):
            line = f"COMPOSE_PROJECT_NAME={project}"
    result.append(line)

for key in keys:
    if key not in seen:
        result.append(f"{key}={secrets.token_hex(32)}")

if "COMPOSE_PROJECT_NAME" not in seen:
    result.append(f"COMPOSE_PROJECT_NAME={project}")

path.write_text("\n".join(result) + "\n", encoding="utf-8")
os.chmod(path, 0o600)
print("PASS: infra/.env criado ou preservado, segredos vazios preenchidos.")
print("PASS: comentários, URLs e demais configurações do modelo preservados.")
print("PASS: permissões 600; valores privados não exibidos.")
PY
# Voltar ao umask anterior para que git pull não crie arquivos públicos em 600
umask "$previous_umask"
```

**Valide as configurações e os segredos sem imprimir o conteúdo do `.env`:**

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
python3 - <<'PY'
from pathlib import Path
import re, stat

p = Path("infra/.env")
env = {}
for line in p.read_text().splitlines():
    if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
        continue
    key, value = line.split("=", 1)
    env[key] = value.strip()
required = [
    "MARIADB_ROOT_PASSWORD", "MARIADB_DATABASE", "DB_APP_PASSWORD",
    "JWT_SECRET", "GRAFANA_ADMIN_USER", "GRAFANA_ADMIN_PASSWORD",
    "ZABBIX_DB_PASSWORD", "ZABBIX_ADMIN_PASSWORD",
    "ZABBIX_GRAFANA_PASSWORD", "ZABBIX_MARIADB_MONITOR_PASSWORD",
]
missing = [key for key in required if not env.get(key)]
assert not missing, "Segredos/configurações obrigatórios ausentes: " + ", ".join(missing)
assert re.fullmatch(r"[a-fA-F0-9]{32,}", env["DB_APP_PASSWORD"]), "DB_APP_PASSWORD exige hexadecimal de 32+ caracteres"
assert re.fullmatch(r"[a-fA-F0-9]{32,}", env["ZABBIX_MARIADB_MONITOR_PASSWORD"]), "Senha do monitor MariaDB exige hexadecimal"
assert len(env["JWT_SECRET"]) >= 32, "JWT_SECRET precisa ter 32+ caracteres"
assert not (stat.S_IMODE(p.stat().st_mode) & 0o077), "Use chmod 600 infra/.env"
secrets = [env[k] for k in required if k.endswith("PASSWORD") or k == "JWT_SECRET"]
assert len(secrets) == len(set(secrets)), "Segredos obrigatórios não podem ser reutilizados"
print("PASS: variáveis, formatos, exclusividade e permissões")
PY
```

Caso alguma verificação falhe, corrija `infra/.env` **sem divulgar valores**. Se `infra/.env` já foi usado para iniciar volumes de MariaDB/Zabbix, **não regenere nem substitua senhas existentes**; isso exige rotação controlada nas respectivas bases. `MFA_ENCRYPTION_KEY` é gerada pelo fluxo histórico, porém a configuração da `main` ainda **não a encaminha explicitamente ao `accounts-api`**; por padrão, o código deriva essa chave de `JWT_SECRET`. O login Google e o provedor de SMS são opcionais.

Agora prossiga com a escolha de branch abaixo e **somente depois** valide o Compose e execute `bash scripts/up-cjbank-local.sh`.

## 2A. Caminho recomendado — branch main atualizada

Na `main`, com alterações locais previamente revisadas:

```bash
cd ~/Projects/CJ-PROJECT || exit 1
git switch main
git pull --ff-only origin main
test -f scripts/up-cjbank-local.sh && test -f infra/docker-compose.https.yml
```

Se `git switch` ou `git pull` acusar conflito, **pare e preserve as alterações locais**; não force o checkout. Siga para a seção **3** quando os arquivos existirem.

## 2B. Manter uma branch de desenvolvimento sem perder o Compose local

Exemplo real: branch `feat/cj-motion-system-2026-11-13` com `infra/docker-compose.yml` modificado para redes dinâmicas e backups locais. **Não é necessário trocar para `main`**.

Os arquivos mínimos da `main` para esse cenário são:

| Componente | Caminho |
| --- | --- |
| Inicialização e testes | `scripts/up-cjbank-local.sh`, `scripts/test-cjbank-local.sh`, `scripts/up-https.sh` |
| Emissão e confiança TLS | `scripts/dev-ca.sh`, `scripts/trust-dev-ca.sh` |
| Sobreposições Compose | `infra/docker-compose.https.yml`, `infra/docker-compose.security.yml` |
| Nginx TLS | `apps/tls-edge/nginx.conf` |
| Firewall com porta interna 8082 e protocolo HTTPS | `apps/firewall/nginx.conf` |

**Atenção:** `git restore --source` substitui o conteúdo dos caminhos listados. Antes, revise se eles contêm alterações locais suas; se contiverem, faça uma integração manual em vez de sobrescrevê-los. O `infra/docker-compose.yml`, o frontend e os backups `.bak` **não aparecem na lista de restauração**.

```bash
cd ~/Projects/CJ-PROJECT || exit 1
git fetch origin main
git status --short --   scripts/up-cjbank-local.sh scripts/test-cjbank-local.sh   scripts/up-https.sh scripts/dev-ca.sh scripts/trust-dev-ca.sh   infra/docker-compose.https.yml infra/docker-compose.security.yml   apps/tls-edge/nginx.conf apps/firewall/nginx.conf

# Execute o restore SOMENTE se não houver alterações locais a preservar
# nos caminhos acima; sua branch atual não será trocada.
git restore --source=origin/main --worktree --   scripts/up-cjbank-local.sh   scripts/test-cjbank-local.sh   scripts/up-https.sh   scripts/dev-ca.sh   scripts/trust-dev-ca.sh   infra/docker-compose.https.yml   infra/docker-compose.security.yml   apps/tls-edge/nginx.conf   apps/firewall/nginx.conf
```

O firewall da branch antiga só escuta 80/8081. A versão HTTPS escuta também **8082** e trata as requisições recebidas nessa porta como HTTPS ao encaminhar para o gateway. A importação do `apps/firewall/nginx.conf` é necessária nesse estado específico; em outras branches, compare as mudanças antes de substituir o arquivo.

Se o firewall HTTP **já estiver rodando**, valide e recarregue a configuração montada antes de iniciar o novo proxy:

```bash
cd ~/Projects/CJ-PROJECT || exit 1
if [ -n "$(sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps --status running -q firewall)" ]; then
  sudo docker compose --env-file infra/.env -f infra/docker-compose.yml exec -T firewall nginx -t &&
  sudo docker compose --env-file infra/.env -f infra/docker-compose.yml exec -T firewall nginx -s reload
fi
```

Se houver erro de Nginx, **não prossiga** até resolvê-lo. Em primeira instalação (sem container anterior), esse passo é dispensado.

## 3. Habilitar domínio, CA e HTTPS (ambas as branches)

```bash
cd ~/Projects/CJ-PROJECT || exit 1

# Conferir que as sobreposições são compatíveis ANTES de subir.
sudo docker compose --profile https --env-file infra/.env   -f infra/docker-compose.yml   -f infra/docker-compose.https.yml   -f infra/docker-compose.security.yml config --quiet

# Configura /etc/hosts, porta 443, certificado e CA; sobe o Compose HTTPS.
bash scripts/up-cjbank-local.sh

# Testes de DNS, TLS, frontend e APIs (não executam login real).
bash scripts/test-cjbank-local.sh
```

**O que o script prepara:** `/etc/hosts` com `127.0.0.1 cjbank.com`; `HTTPS_BIND_ADDRESS=127.0.0.1`, `HTTPS_PORT=443`, `PORTAL_BASE_URL=https://cjbank.com`, `GOOGLE_CALLBACK_URL=https://cjbank.com/api/auth/google/callback` em `infra/.env`; certificado com SAN `DNS:cjbank.com` e chave privados em `infra/.local-ca/`; CA confiável no Debian e nos perfis Firefox existentes; `tls-edge` Nginx na porta 443; overlay que retira a publicação HTTP do firewall nas portas 8080/8090. O script cria backup privado de `infra/.env` quando necessário.

**Firefox:** abra o Firefox ao menos uma vez para criar o perfil, se for uma instalação nova. Após a execução, **feche totalmente e abra o Firefox novamente**. Se o script informou que nenhum perfil NSS foi encontrado, abra o Firefox uma vez, feche e repita `bash scripts/trust-dev-ca.sh`. Não ignore avisos de certificado e não use `curl -k` como solução.

## 4. Checklist de aceite

```bash
cd ~/Projects/CJ-PROJECT || exit 1
getent ahostsv4 cjbank.com | head -1
grep -n 'cjbank.com' /etc/hosts
sudo ss -ltnp | grep ':443 ' || true
sudo docker compose --profile https --env-file infra/.env   -f infra/docker-compose.yml   -f infra/docker-compose.https.yml   -f infra/docker-compose.security.yml ps
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt   -verify_hostname cjbank.com infra/.local-ca/server.crt
curl --noproxy '*' --fail --show-error -I https://cjbank.com
curl --noproxy '*' --fail --show-error https://cjbank.com/tls-health
```

Esperado: `cjbank.com` resolve para **127.0.0.1**, a porta **127.0.0.1:443** está ativa, `tls-edge` está em execução, a verificação de CA+hostname passa, HTTP retorna **200** e `/tls-health` retorna **tls-ok**. Depois abra `https://cjbank.com` **no Firefox do mesmo host** e verifique login, dashboard e requisições `/api/...` com dados fictícios; HTTP 200 não comprova login.

## 4A. Comandos de inicialização, reinicialização e atualização posteriores

Após configurar o `infra/.env` e a CA uma vez, use **sempre o mesmo clone e os mesmos overlays HTTPS**. Os comandos abaixo não apagam volumes e são executados **da raiz Git**.

### Iniciar a aplicação completa (primeira vez ou após reiniciar o Kali)

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || { echo "ERRO: configure infra/.env primeiro"; exit 1; }
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh
```

O script verifica o hostname local, renova o certificado do servidor quando necessário, configura a confiança no Debian/Firefox, recompila e inicia a stack com `docker compose --profile https`, `infra/docker-compose.yml`, `infra/docker-compose.https.yml` e `infra/docker-compose.security.yml`. **Não use `sudo bash scripts/up-cjbank-local.sh`**. Para apenas iniciar serviços com a CA já configurada, `bash scripts/up-https.sh` também funciona, mas não faz a checagem de renovação por SAN do domínio que o primeiro script faz.

### Atualizar o código da main e aplicar mudanças em todos os componentes

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
git branch --show-current
git status -sb
# Verifique que a branch é main e preserve alterações locais antes de atualizar.
git pull --ff-only origin main || exit 1
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh
```

Não gere novas senhas nem substitua `infra/.env` quando já houver MariaDB/Zabbix persistidos. Rebuild de imagens não realiza migração SQL automaticamente em volumes existentes.

### Aplicar apenas uma alteração visual no frontend (por exemplo: remover a faixa superior da landing page)

Quando o `git pull` afetar somente os arquivos de interface e os outros serviços estiverem funcionando, é possível reconstruir **apenas `frontend`**:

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
  https://cjbank.com/ >/dev/null
```

**Esse comando não reinicia MariaDB, APIs ou Zabbix.** No Firefox, recarregue com **Ctrl+Shift+R** para descartar o cache. Ele pressupõe que os outros serviços já estejam ligados e que nenhuma alteração de backend/Compose precise ser aplicada; caso contrário use o início completo.

### Verificar containers, logs e parar sem apagar dados

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1

# Estado dos serviços no MESMO modo HTTPS:
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml ps

# Logs recentes de serviço web:
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml logs --tail=100 frontend firewall gateway tls-edge

# Parar containers preservando volumes:
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml stop
```

Para iniciar novamente, execute `bash scripts/up-cjbank-local.sh` como usuário normal. Não use `down -v`, `docker system prune --volumes` nem substitua o banco existente. No modo **HTTP base** os comandos são diferentes; não misture modos no mesmo projeto.

## 5. Diagnóstico rápido de problemas recorrentes

| Sintoma | Causa provável / ação |
| --- | --- |
| `ls: cannot access scripts/up-cjbank-local.sh` | Branch antiga; `git branch --show-current`, `git fetch origin main`, escolha **2A** ou **2B**. |
| `cjbank.com` resolve para um IP público (ex.: `75.126.104.246`) | Falta mapeamento `127.0.0.1 cjbank.com` no `/etc/hosts` **deste computador**; execute o instalador. Não tente usar o IP público. |
| `ss` não mostra porta 443 / `curl: (7) Connection refused` | Não há processo HTTPS: confirme `tls-edge` no Compose **com overlays** e consulte logs. |
| `infra/.local-ca/server.crt: No such file` | A CA/certificado ainda não foram gerados no host; execute `bash scripts/up-cjbank-local.sh`. |
| `502 Bad Gateway` / `connection refused firewall:8082` | Firewall antigo sem escuta `8082` ou configuração ainda não recarregada; confira **2B**, `nginx -t`, reload e logs. |
| `curl: (60) SSL certificate problem` / Firefox `SEC_ERROR_UNKNOWN_ISSUER` | CA não foi confiada pelo SO/perfil Firefox: `bash scripts/trust-dev-ca.sh` (como usuário normal), reinicie o Firefox. |
| `certificate is not valid for cjbank.com` | Certificado sem SAN correto; use `up-cjbank-local.sh` (revalida/emite e recria o TLS-edge quando necessário). |
| `bind: address already in use` na porta 443 | Outro processo escutando: verifique `sudo ss -ltnp | grep ':443 '` antes de alterar qualquer serviço. |
| Falha de `docker compose config` em `!override` | Compose v2 antigo; atualize para v2.24+; não remova a tag para esconder o erro. |
| `curl` funciona mas Firefox não | Reinicie navegador, confira perfil NSS, configurações de proxy, se há resolução local e exceções de DNS; não enfraqueça a validação TLS. |
| Redes Docker conflitam / `overlap` | Ajuste com cuidado apenas os CIDRs da instalação; preserve `infra/docker-compose.yml` local e valide `docker compose config`. Não apague redes/volumes usados por outros projetos. |

Para logs de borda:

```bash
sudo docker compose --profile https --env-file infra/.env   -f infra/docker-compose.yml   -f infra/docker-compose.https.yml   -f infra/docker-compose.security.yml   logs --tail=80 tls-edge firewall gateway frontend
```

## 6. Limites e segurança

- **`cjbank.com` aqui não é um endereço público do projeto.** O `/etc/hosts` altera a resolução só nesta máquina; em outra, pode alcançar um domínio de terceiros. Não publique dados nem divulgue a URL como produção.
- **Não exponha `127.0.0.1:443` à Internet** nem copie a chave privada `ca.key` ou `server.key` para clientes. A CA do laboratório não é publicamente confiável.
- O acesso pelo **celular ou outro PC** requer arquitetura adicional (DNS controlado, bind/rede, controle de acesso e certificados apropriados), não apenas esse tutorial.
- O `GOOGLE_CALLBACK_URL` local não garante OAuth habilitado: depende das configurações e URIs autorizadas no provedor. Login local não depende dele.
- Os comandos fazem alterações operacionais no computador em que forem executados; a existência deste guia no GitHub **não significa que essa instalação foi testada**.

Documentação complementar: [HTTPS local e evidências](https-local.md) (disponível na `main`), [guia de instalação geral](../historico/validacoes/instalacao-e-testes.md), [segurança](../SECURITY_BOUNDARIES.md), [operações](../OPERATIONS_RUNBOOK.md).
