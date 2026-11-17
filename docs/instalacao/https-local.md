# CJ Bank — operação HTTPS local, domínio `cjbank.com` e validações reproduzíveis

> **Atualizado:** 14/11/2026 (horário de Brasília; últimas requisições registradas em 15/11 UTC).  
> **Escopo:** frontend web no Debian, Docker Compose, certificado TLS privado de laboratório e rota local `https://cjbank.com`.  
> **Evidência:** comandos e saídas fornecidos pelo operador neste ciclo. Não é uma homologação pública, nem comprova transações completas, OAuth, mobile, invasão/HA ou navegação Firefox em `cjbank.com`.
>
> **Entrada recomendada do laboratório:** `https://cjbank.com` (sem porta, **somente no computador configurado**).  
> **Entrada histórica:** `https://localhost:8443` no modo HTTPS original.  
> **Modo HTTP original:** `http://localhost:8080` quando iniciado apenas pelo Compose base; **não** é publicado no host pelo overlay HTTPS.

> **Novo computador ou branch de desenvolvimento?** Comece em [Instalação em outro PC — pré-requisitos, branches, dados e HTTPS](novo-computador.md). O roteiro abaixo supõe que os arquivos HTTPS já existam na sua cópia local. Na `feat/cj-motion-system-2026-11-13`, também faltam os overlays e o firewall com escuta interna `8082`; importar só `up-cjbank-local.sh` não é suficiente. O comando `git pull --ff-only origin main` mostrado abaixo destina-se à branch `main`, não a uma feature com arquivos modificados.

## 1. Início rápido no Debian

Pré-requisitos: Docker Engine, Compose v2 compatível com `!override` (2.24+), Git, `curl`, `openssl`, `ca-certificates`, privilégios `sudo` e `infra/.env` com os segredos obrigatórios já configurados.

```bash
cd ~/Projects/CJ-PROJECT
git status -sb
git pull --ff-only origin main
bash -n scripts/dev-ca.sh scripts/trust-dev-ca.sh scripts/up-https.sh scripts/up-cjbank-local.sh

# Primeiro start, reinicialização e renovação, quando necessária:
bash scripts/up-cjbank-local.sh
```

**Não execute esses scripts com `sudo bash`.** Eles solicitam privilégios apenas nas operações necessárias (incluindo Docker e atualização de certificados). Não rode `docker compose down -v`, não remova `infra/.local-ca` e não gere novos segredos para um banco persistente.

Para repetir o conjunto de verificações sem modificar o sistema, rode **`bash scripts/test-cjbank-local.sh`**. Esse script foi adicionado depois da execução relatada e precisa de confirmação própria no host. Depois, reinicie o Firefox se já estiver aberto e entre em **`https://cjbank.com`**. A resolução personalizada é exclusiva deste Debian, via `/etc/hosts`. Não existe registro ou controle de domínio público.

## 2. Arquitetura HTTPS efetiva

```mermaid
flowchart TD
    B["Firefox / curl no host Debian"] --> H["/etc/hosts: cjbank.com → 127.0.0.1"]
    H --> T["HTTPS 127.0.0.1:443<br/>tls-edge (Nginx; certificado da CA local)"]
    T --> F["HTTP privado: firewall:8082"]
    F --> G["gateway:80"]
    G --> FE["frontend:3000"]
    G --> AU["auth-service:3000"]
    G --> AC["accounts-api:3000"]
    G --> PA["payments-service:3000"]
    AU --> DB[("MariaDB 11.4")]
    AC --> DB
    PA --> AC
```

TLS termina em `tls-edge` (`apps/tls-edge/nginx.conf`), que encaminha tráfego para `firewall:8082`; o firewall aplica os controles HTTP e segue para o gateway. A rede interna Docker segue usando HTTP entre os serviços: **não** é mTLS fim a fim. O overlay `infra/docker-compose.https.yml` utiliza a política de hardening de `infra/docker-compose.security.yml`.

A porta 443 fica restrita a `127.0.0.1` no modo de domínio local. O overlay HTTPS remove as publicações HTTP `8080/8090` do serviço firewall no host, mas não torna inacessíveis automaticamente as portas locais separadas de monitoramento (Grafana/Zabbix/Prometheus etc.). Nenhuma porta precisa ser liberada na Internet para esse cenário.

## 3. O que cada script faz

| Arquivo | Responsabilidade |
| --- | --- |
| `scripts/up-cjbank-local.sh` | Confere entrada `/etc/hosts` (bloqueia conflitos), preserva segredos e volumes, cria backup privado de `infra/.env`, define bind `127.0.0.1`, porta `443`, `PORTAL_BASE_URL` e `GOOGLE_CALLBACK_URL`, valida/renova o certificado, executa o start HTTPS e testa as rotas em `cjbank.com`. |
| `scripts/dev-ca.sh` | Cria CA privada se ainda não existir; assina certificado de servidor, com SAN para `localhost`, `127.0.0.1`, IP LAN opcional e `HTTPS_CERT_DNS` opcional (no modo local: `cjbank.com`). Certificado leaf de 60 dias; a CA existente é reutilizada. |
| `scripts/trust-dev-ca.sh` | Confia na CA **apenas no host de desenvolvimento**, no Debian e em perfis Firefox/NSS existentes. Resolve o caminho explícito `/usr/sbin/update-ca-certificates`, executa atualização do bundle e verifica a cadeia. |
| `scripts/up-https.sh` | Inicia o Compose com overlays HTTPS + segurança; verifica prontidão por CA explícita, depois confiança normal do host, páginas e APIs; pode recriar o TLS-edge quando a variável `HTTPS_RECREATE_TLS_EDGE=1` está configurada. |
| `scripts/test-cjbank-local.sh` | Validação automática **de leitura apenas**: resolução local, cadeia+SAN com CA do projeto e bundle do Debian, servidor TLS, páginas HTML/JS e health checks Auth/Accounts/Payments. Não valida login no Firefox. |
| `scripts/test-https.sh` | Teste básico de certificado e endpoints com CA explícita; por padrão espera porta 8443, a menos que `HTTPS_PORT` esteja exportada para a sessão. |

**Atenção à validade:** iniciar somente `up-https.sh` não implica renovar um leaf já existente. Para o domínio local, reutilize `up-cjbank-local.sh`, que reemite quando faltar SAN/cadeia ou estiver a até sete dias do vencimento, e recarrega o TLS-edge.

## 4. Variáveis de ambiente e arquivos locais

Após `up-cjbank-local.sh`, os seguintes valores são gravados em `infra/.env`:

```dotenv
HTTPS_BIND_ADDRESS=127.0.0.1
HTTPS_PORT=443
PORTAL_BASE_URL=https://cjbank.com
GOOGLE_CALLBACK_URL=https://cjbank.com/api/auth/google/callback
```

Não copie essas linhas sobre um `.env` real sem verificar contexto: **o script realiza essas edições preservando todas as demais variáveis**. O backup privado da configuração anterior fica em `infra/.local-ca/env-before-local-cjbank.bak` (contém **segredos**: não publique nem envie para logs). O `infra/.env.example` é apenas modelo e pode manter o modo antigo 8443; não é o estado efetivo da máquina.

O arquivo `/etc/hosts` terá `127.0.0.1 cjbank.com` com comentário `CJ-PROJECT local only`. Isso encobre qualquer resolução pública desse nome **neste computador**. `cjbank.com` pode ser domínio real de terceiros: não é registrado nem adquirido pelo projeto, e não deve ser anunciado como endereço público.

Os certificados ficam em `infra/.local-ca/`:
- `ca.crt`: certificado público da **CA local**, instalado no trust store do Debian e dos perfis Firefox/NSS no host controlado;
- `ca.key`: **chave privada da CA**, sigilo absoluto, nunca comitar, compartilhar ou copiar para clientes;
- `server.crt` e `server.key`: certificado e chave TLS do servidor montados no `tls-edge`; `server.key` é privada;
- `leaf.ext`: extensão com `subjectAltName`, incluindo `DNS:cjbank.com` no modo personalizado.

Para sistemas reais ou outros dispositivos sem confiança pré-configurada, **precisa de domínio sob controle do operador e certificado publicamente confiável**. A CA local não vira pública por estar instalada no Debian.

## 5. Validações novas — sequência de ponta a ponta

Execute após `bash scripts/up-cjbank-local.sh`. **Atalho de verificação técnica:** `bash scripts/test-cjbank-local.sh`, sem `sudo` e sem alterar o ambiente; cada teste detalhado também está documentado individualmente abaixo.

### 5.1 Resolução local e porta

```bash
getent ahostsv4 cjbank.com | head -n 3
grep -nE '(^|[[:space:]])cjbank\.com([[:space:]]|$)' /etc/hosts
sudo ss -ltnp | grep ':443 '
```

Esperado: `127.0.0.1` para `cjbank.com` e serviço ouvindo na porta 443 em loopback. Não utilize `0.0.0.0` para o cenário local.

### 5.2 CA, cadeia e nome DNS (validação **que falha corretamente**)

```bash
cd ~/Projects/CJ-PROJECT
openssl verify -CAfile infra/.local-ca/ca.crt \
  -verify_hostname cjbank.com infra/.local-ca/server.crt
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt \
  -verify_hostname cjbank.com infra/.local-ca/server.crt
openssl x509 -in infra/.local-ca/server.crt -noout -dates -ext subjectAltName
```

As duas verificações devem imprimir `infra/.local-ca/server.crt: OK`; `subjectAltName` deve conter `DNS:cjbank.com`. **Não use apenas `openssl x509 -checkhost` como condição de sucesso**: versões do OpenSSL podem imprimir `does NOT match` e ainda assim não fornecer o código de saída apropriado para automação; o script atual usa `openssl verify -verify_hostname`.

### 5.3 HTTPS com confiança padrão, sem exceções TLS

```bash
curl --noproxy '*' -I https://cjbank.com
curl --noproxy '*' -fsS https://cjbank.com/tls-health
```

Esperado: `HTTP/1.1 200 OK` e `tls-ok`. **Não** usar `-k` ou `--insecure`.

### 5.4 Frontend e APIs reais

```bash
for rota in / /login.html /dashboard.html /assets/js/login.js \
  /api/auth/health /api/accounts/health /api/payments/health; do
  printf '%-36s ' "$rota"
  curl --noproxy '*' --fail --silent --show-error \
    -o /dev/null -w 'HTTP %{http_code}\n' "https://cjbank.com$rota"
done
```

Esperado: `200` para cada rota com a stack íntegra. **Status HTTP 200 não é prova de login, sessão, saldo ou transação**; use uma conta fictícia e o Firefox para validar esse fluxo.

### 5.5 Navegador e chamadas same-origin

Feche completamente o Firefox e abra `https://cjbank.com`; não aceite exceções de certificado. Na página de login, pressione `F12` → **Rede** e faça login com credenciais **fictícias que você controla**. Verifique as chamadas `/api/auth/login`, `/api/accounts/me`, saldo e extrato, sem enviar senhas/tokens para terceiros. Confirme que as URLs são `https://cjbank.com/api/...`, e não `http://localhost:8080` ou `https://localhost:8443`. O acesso com Firefox ao domínio personalizado ainda precisa de confirmação operacional específica; o teste `curl` já foi confirmado.

### 5.6 Certificados e cabeçalhos

```bash
curl --noproxy '*' -sSI https://cjbank.com/ \
  | grep -Ei '^(HTTP/|server:|x-content-type-options:|x-frame-options:|referrer-policy:)'
```

Na execução observada, `X-Content-Type-Options`, `X-Frame-Options` e `Referrer-Policy` apareceram **duplicados** (presentes tanto no TLS-edge quanto no firewall). Não impediu HTTP 200, mas a consolidação dos cabeçalhos continua pendente. A saída não comprova HSTS, CSP, auditoria externa ou adequação para produção.

### 5.7 Estado e logs Docker

```bash
cd ~/Projects/CJ-PROJECT
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml ps

sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml \
  logs -f --tail=50 tls-edge firewall gateway frontend auth-service
```

O log TLS-edge deve registrar as requisições recebidas. O warning `cannot modify ... default.conf (read-only file system?)` já foi observado com containers Nginx endurecidos e não foi fatal naquele start; investigue se vier acompanhado de falha no healthcheck.

### 5.8 Verificar o modo HTTP original, sem tornar a porta pública

```bash
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml config --format json \
  | python3 -c 'import json,sys; x=json.load(sys.stdin); print("firewall ports:", x["services"]["firewall"].get("ports", [])); print("tls-edge ports:", x["services"]["tls-edge"].get("ports", []))'
```

Com o overlay HTTPS ativo, espera-se `firewall ports: []` e um bind local `127.0.0.1:443` para o TLS-edge. A execução do Compose **sem** overlay HTTPS é um modo diferente; não misture os testes.

## 6. Erros reais encontrados e como foram corrigidos

| Sintoma real | Diagnóstico | Correção / validação |
| --- | --- | --- |
| `SEC_ERROR_UNKNOWN_ISSUER` no Firefox em `localhost:8443` | CA local não era confiável no navegador. `curl --cacert` funcionava porque forçava CA explicitamente. | `scripts/trust-dev-ca.sh` instala CA no sistema e perfis Firefox/NSS existentes; reiniciar Firefox. |
| `curl: (60) unable to get local issuer certificate` sem `--cacert` | `/etc/ssl/certs/ca-certificates.crt` não incluía a CA. `curl` usava esse bundle e não havia overrides de ambiente. | Instalar `ca.crt` em `/usr/local/share/ca-certificates` e executar `sudo /usr/sbin/update-ca-certificates --fresh`. Script automático corrigido para não ignorar `/usr/sbin` ausente do PATH do usuário. |
| `TLS-edge nao ficou pronto` com container Running | Checagem confundia prontidão HTTPS com confiança de CA do host e ocultava erro. | `up-https.sh` separa health por CA explícita de trust store padrão; mostra erros reais. |
| `Hostname cjbank.com does NOT match certificate` e `curl: (60) no alternative certificate subject name` | Leaf antigo tinha SAN `localhost`, não `cjbank.com`; uso de `openssl x509 -checkhost` não era condição de erro segura. | `scripts/up-cjbank-local.sh` e `scripts/dev-ca.sh` agora usam `openssl verify -verify_hostname`; renovam leaf e recriam TLS-edge quando necessário. |
| `zabbix-bootstrap: host.update failed; Interface is linked to item...` | Zabbix recusou atualizar interfaces vinculadas a itens de MariaDB. | No host do operador, remover a chave `interfaces` do payload de `host.update` (mantendo-a no `host.create`) e recriar apenas o bootstrap resolveu; **a versão `main` consultada em 14/11 ainda contém `"interfaces": interfaces` em `host.update`**, portanto a correção local deve ser reconciliada antes de declarar o bug definitivamente corrigido no repositório. |
| `google_oauth_disabled` nos logs | Variáveis `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` e callback ausentes. | Não é erro de TLS; login local continua disponível. OAuth exige configuração externa correta e callback que o provedor aceite. |

Não apague `ca.key`, não instale uma nova CA para cada renovação e não desative a validação de certificados como atalho.

## 7. Evidências efetivamente observadas (14/11/2026)

**Confirmado pelos logs/saídas fornecidos pelo operador:**
- Bootstrap Zabbix local: `Updated monitored host: bank-db-mariadb`, `Provisioned the least-privilege grafana_reader account`, `Zabbix bootstrap completed`.
- `bash scripts/test-https.sh localhost`: `PASS: HTTPS com CA verificada e APIs acessiveis`.
- `openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt infra/.local-ca/server.crt`: `OK` **após** atualizar o bundle de CAs do Debian.
- `curl --noproxy '*' -I https://localhost:8443` e, no novo modo, `https://cjbank.com`: HTTP 200.
- `bash scripts/up-cjbank-local.sh`: passou no final após correção do hostname; `openssl verify` confirmou hostname e CA; retornaram **HTTP 200** as rotas `/`, `/login.html`, `/api/auth/health`, `/api/accounts/health`, `/api/payments/health`.
- `tls-edge`, firewall, gateway, frontend e APIs mostraram rotas HTTP 200 nos logs de teste anteriores. O frontend e APIs foram vistos Healthy/Running em `docker compose up`.
- Cabeçalhos básicos de segurança presentes, mas alguns duplicados.

**Não verificado neste ciclo:** login/dashboard interativo em `cjbank.com` no Firefox após último bootstrap; renovação automática futura por agendador; acesso remoto; dispositivo mobile/Expo Go/NFC; HA/failover efetivo; stress/load test; autenticação Google; segurança de produção. Não confundir teste de rotas com teste de operação bancária.

## 8. Histórico de alterações versionadas

| Referência | Propósito |
| --- | --- |
| [PR #62](https://github.com/joao-henrike/CJ-PROJECT/pull/62) | Confiar automaticamente na CA local em Debian/Firefox ao iniciar HTTPS. |
| [PR #63](https://github.com/joao-henrike/CJ-PROJECT/pull/63) | Corrigir o falso diagnóstico de prontidão TLS e tornar explícitas falhas de confiança no host. |
| [PR #64](https://github.com/joao-henrike/CJ-PROJECT/pull/64) | Executar a atualização de CAs mesmo quando `/usr/sbin` está fora do PATH do usuário. |
| [PR #65](https://github.com/joao-henrike/CJ-PROJECT/pull/65) | Criar domínio local em `/etc/hosts`, porta HTTPS 443, SAN e script de inicialização do `cjbank.com`. |
| [PR #66](https://github.com/joao-henrike/CJ-PROJECT/pull/66) | Usar `openssl verify -verify_hostname` e testar o certificado apresentado realmente pelo Nginx. |

O relatório do operador confirma o resultado local depois dessas alterações. O GitHub Actions comprova apenas os jobs/commits efetivamente concluídos; não substituir o relato de execução no host por status de CI.

## 9. Operação segura, rollback e manutenção

- **Iniciar/reiniciar mantendo dados:** `bash scripts/up-cjbank-local.sh` (recomendado) ou `bash scripts/up-https.sh` após o domínio já configurado.
- **Atualizar código:** `git status -sb && git pull --ff-only origin main`; se houver alterações locais, resolva antes de modificar branch ou descartar arquivos.
- **Verificação automática somente leitura:** `bash scripts/test-cjbank-local.sh`; não testou credenciais, OAuth ou Firefox interativo. 
- **Verificar vencimento:** `openssl x509 -in infra/.local-ca/server.crt -noout -dates`. Rode o script do domínio antes do vencimento; não há agendador de renovação comprovado.
- **Voltar ao modo original `localhost:8443`:** revise manualmente, com backup, somente `HTTPS_PORT=8443`, `PORTAL_BASE_URL` e `GOOGLE_CALLBACK_URL` em `infra/.env`; reinicie com `bash scripts/up-https.sh`. A entrada `/etc/hosts` permanece até ser retirada de forma controlada; evite restaurar o backup inteiro sem verificar segredos alterados após a criação.
- **Reverter a substituição de nome público:** retire somente a linha com comentário `# CJ-PROJECT local only` de `/etc/hosts` usando editor com sudo e verifique `getent ahostsv4 cjbank.com`. Não apague entradas de outros projetos.
- **Não usar `down -v`** em volumes de MariaDB, Grafana e Zabbix. Não divulgar o `.env`, `ca.key`, `server.key` ou arquivos de backup.
- **Escopo estritamente local:** nunca anuncie `cjbank.com` como domínio registrado do CJ Bank, nem abra `127.0.0.1:443` para a Internet.

## 10. Documentação relacionada

[Centro de documentação](../README.md) · [Arquitetura](../ARCHITECTURE_CURRENT.md) · [Instalação e testes](../historico/validacoes/instalacao-e-testes.md) · [Runbook](../OPERATIONS_RUNBOOK.md) · [Segurança](../SECURITY_BOUNDARIES.md) · [Matriz de validação](../VALIDATION_MATRIX.md) · [HTTPS/CA e mobile](../MOBILE_HTTPS_CA.md) · [Monitoramento](../../monitoring/README.md).
