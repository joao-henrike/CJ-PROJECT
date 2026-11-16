<p align="center">
  <img src="assets/cj-bank-banner.jpg" alt="CJ BANK" width="100%" />
</p>

# CJ Bank — Plataforma de demonstração bancária e governança em cibersegurança

> **Documentação atualizada em 16/11/2026:** [Centro de documentação](docs/README.md) · **[Instalação em outro PC: HTTPS, domínio e recuperação de branches](docs/INSTALL_HTTPS_NEW_PC.md)** · [HTTPS local cjbank.com — operação e histórico](docs/HTTPS_LOCAL_CJBANK.md). Os procedimentos do modo HTTP original e os testes históricos permanecem documentados, mas não representam a URL efetiva de quem ativou o overlay HTTPS.

Projeto acadêmico de um banco fictício, executado em Docker Compose, com frontend, APIs Python/FastAPI, MariaDB 11.4 transacional (e PostgreSQL dedicado ao Zabbix), proxy reverso, firewall HTTP, monitoramento, logs centralizados e um autoscaler opcional.

> **Aviso:** todos os clientes, saldos, chaves e pagamentos são dados de laboratório. O Pix é simulado no ledger local: não existe integração com SPI/DICT do Banco Central e nenhuma movimentação real de dinheiro. Não use este repositório como sistema bancário de produção.

## Documentação técnica integral da `main` (16/11/2026)

**Comece pelo [Centro de documentação](docs/README.md)**. A auditoria da `main` organiza todas as tecnologias, suas versões declaradas, configurações e aplicação no projeto, sem confundir código com testes executados:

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

## Instalação e primeiro start

### Domínio local `https://cjbank.com` (Debian)

Para usar a URL limpa `https://cjbank.com` **somente neste computador**, **primeiro copie o modelo completo para `infra/.env` e gere os segredos** conforme a seção **«3. Configure o projeto e gere os segredos»** abaixo ou o [guia atualizado de instalação do zero](docs/INSTALL_HTTPS_NEW_PC.md). **Somente depois**, execute `bash scripts/up-cjbank-local.sh` na raiz do repositório, sem `sudo`. Esse instalador **não cria `infra/.env` nem gera credenciais**; o script:

- adiciona, se necessário, `127.0.0.1 cjbank.com` ao `/etc/hosts` com sudo, sem alterar mapeamentos conflitantes;
- faz backup privado de `infra/.env` em `infra/.local-ca/env-before-local-cjbank.bak` e ajusta somente HTTPS para `127.0.0.1:443`, `PORTAL_BASE_URL` e `GOOGLE_CALLBACK_URL`;
- reaproveita a CA local, emitindo um novo certificado de servidor somente quando necessário, com SAN `DNS:cjbank.com` (e `DNS:localhost`);
- inicia a stack Docker e testa `https://cjbank.com` sem `curl -k`, mantendo os volumes.

Depois, feche e abra o Firefox e acesse **`https://cjbank.com`** sem porta. As próximas inicializações podem continuar usando `bash scripts/up-https.sh`, pois a configuração fica em `infra/.env`; execute novamente `up-cjbank-local.sh` para renovar o certificado com o SAN do domínio.

**Importante:** `cjbank.com` é um nome de domínio público em potencial. Essa configuração local oculta qualquer site público de mesmo nome **neste computador**. Ela não registra o domínio, não altera DNS público e não permite acesso de outros dispositivos. Não abra a porta 443 para a Internet. Login com Google exige cadastrar o novo callback no provedor, se estiver habilitado. Em produção, utilize um domínio realmente sob seu controle e certificado de CA pública.

### HTTPS automático no ambiente local (Debian/Firefox)

Para abrir o frontend web já em HTTPS **sem importar certificados manualmente**, depois de configurar `infra/.env` execute:

```bash
bash scripts/up-https.sh
```

Esse comando usa a porta definida em `infra/.env` — **443 após executar `up-cjbank-local.sh`**, ou 8443 no modo antigo. O script reutiliza (ou cria) a CA local, configura confiança no Debian e nos perfis Firefox/NSS existentes, inicia o TLS-edge e valida páginas e APIs. Execute **sem sudo**; ele solicita sudo apenas para modificar a confiança do sistema e operar o Docker. Feche e reabra o Firefox se já estiver aberto. A instalação de `libnss3-tools` pode ser feita automaticamente via apt.

A CA é específica deste computador e **não é uma CA pública**. Não distribua `infra/.local-ca/ca.key`, não instale essa CA em dispositivos não controlados e não exponha esse laboratório na Internet. Para HTTPS público e sem configuração por dispositivo, use um domínio com certificado de uma autoridade pública (por exemplo, Let's Encrypt). O comando Docker Compose puro não consegue instalar confiança no navegador do host; use o script acima como ponto de entrada.


### Pré-requisitos

- Kali Linux ou outra distribuição Linux com acesso à Internet.
- Docker Engine iniciado e o plugin **Docker Compose v2**.
- `unzip` e OpenSSL (`openssl`) para extrair o ZIP e gerar os segredos.
- Portas locais livres: 8080, 8090, 8081, 18080, 3001, 9090, 9093, 8082, 9100, 3100 e 3307.

Se `docker compose version` não funcionar, instale o plugin Compose v2 seguindo a [documentação oficial do Docker para Linux](https://docs.docker.com/compose/install/linux/). Não confunda o comando atual `docker compose` com o antigo `docker-compose`.

### 1. Clone a branch principal (`main`)

Use a branch `main` como ponto de entrada do projeto. O clone mantém o histórico Git e permite executar os validadores que consultam branches, commits e arquivos versionados.

```bash
mkdir -p ~/Projects
git clone --branch main --single-branch https://github.com/joao-henrike/CJ-PROJECT.git ~/Projects/CJ-PROJECT
cd ~/Projects/CJ-PROJECT
```

A estrutura esperada é:

```text
~/Projects/CJ-PROJECT/
├── .git/
├── infra/
│   ├── docker-compose.yml
│   ├── docker-compose.test.yml
│   └── .env.example
├── apps/
├── db/
├── docs/
├── monitoring/
└── scripts/
```

Confirme a raiz antes de continuar:

```bash
test -f infra/docker-compose.yml && git branch --show-current
```

O segundo comando deve mostrar `main`. Para atualizar um clone existente, confira primeiro `git status -sb`; não sobrescreva alterações locais sem revisá-las.

### 2. Verifique e inicie o Docker

No terminal do Kali, execute:

~~~bash
docker --version
docker compose version
sudo systemctl enable --now docker
~~~

O comando `docker compose version` precisa funcionar antes de iniciar a stack. O comando `systemctl` habilita o serviço Docker na inicialização e o inicia agora.

### 3. Configure o projeto e gere os segredos

Os comandos seguintes consideram que a pasta extraída se chama `CJ-PROJECT`. Se você usou outro nome, altere o caminho do `cd`.

Copie e execute o bloco inteiro:

~~~bash
cd ~/Projects/CJ-PROJECT

# Confere se estamos na raiz correta
if [ ! -f infra/docker-compose.yml ]; then
    echo "ERRO: infra/docker-compose.yml não encontrado."
    echo "Entre na pasta raiz onde o ZIP foi extraído."
    exit 1
fi

# Cria o arquivo de ambiente sem sobrescrever um já existente
cp -n infra/.env.example infra/.env

# Define um nome exclusivo para esta instalação local
sed -i 's/^COMPOSE_PROJECT_NAME=.*/COMPOSE_PROJECT_NAME=cj-project-main-local/' infra/.env

# Preenche somente os segredos vazios, preservando os que já existem
for key in \
    MARIADB_ROOT_PASSWORD \
    DB_APP_PASSWORD \
    JWT_SECRET \
    GRAFANA_ADMIN_PASSWORD \
    ZABBIX_DB_PASSWORD \
    ZABBIX_ADMIN_PASSWORD \
    ZABBIX_GRAFANA_PASSWORD \
    ZABBIX_MARIADB_MONITOR_PASSWORD \
    MFA_ENCRYPTION_KEY
do
    current="$(grep -m1 "^${key}=" infra/.env | cut -d= -f2- || true)"

    if [ -z "$current" ]; then
        value="$(openssl rand -hex 32)"

        if grep -q "^${key}=" infra/.env; then
            sed -i "s|^${key}=.*|${key}=${value}|" infra/.env
        else
            printf '%s=%s\n' "$key" "$value" >> infra/.env
        fi
    fi
done

chmod 600 infra/.env

echo "Configuração local pronta."
~~~

O bloco mantém os valores existentes e preenche somente as variáveis secretas que estiverem vazias. Ele também restringe as permissões de leitura do arquivo ao usuário proprietário.

**Não é necessário configurar Google OAuth nem um provedor de SMS para começar a usar o login local de demonstração.** O OAuth do Google só funciona quando suas credenciais são configuradas separadamente. Não compartilhe `infra/.env`: ele contém os segredos locais.

### 4. Valide e inicie o Banco Aurora / CJ Bank — modo HTTP base histórico

Ainda na raiz `~/Projects/CJ-PROJECT`, valide a configuração do Compose:

~~~bash
sudo docker compose \
  -p cj-project-main-local \
  --env-file infra/.env \
  -f infra/docker-compose.yml \
  config --quiet
~~~

**Não execute o próximo `up` somente com `-f infra/docker-compose.yml` se você já estiver usando a configuração `cjbank.com` com overlays HTTPS**. Para essa configuração, use `bash scripts/up-cjbank-local.sh` no lugar dos comandos históricos desta etapa.

Se estiver intencionalmente usando o modo HTTP base (sem overlays), construa e inicie os serviços:

~~~bash
sudo docker compose \
  -p cj-project-main-local \
  --env-file infra/.env \
  -f infra/docker-compose.yml \
  up -d --build
~~~

Confira o estado dos containers:

~~~bash
sudo docker compose \
  -p cj-project-main-local \
  --env-file infra/.env \
  -f infra/docker-compose.yml \
  ps
~~~

A primeira inicialização baixa imagens, constrói os serviços e inicializa os bancos. Pode levar alguns minutos. Se algum serviço ficar reiniciando ou não ficar saudável, consulte os logs:

~~~bash
sudo docker compose \
  -p cj-project-main-local \
  --env-file infra/.env \
  -f infra/docker-compose.yml \
  logs --tail=100
~~~

O nome `cj-project-main-local` isola esta instalação de outras stacks do Compose. Avisos sobre containers órfãos de outro projeto não significam, por si só, que seja necessário apagá-los; não use `--remove-orphans` sem verificar a que projeto esses containers pertencem.

### 5. Abra o projeto

Quando os serviços estiverem inicializados, abra estas URLs no navegador **do próprio computador que executa o Docker**:

| Serviço | Endereço |
|---|---|
| Banco Aurora / aplicação principal **(modo HTTPS recomendado)** | [https://cjbank.com](https://cjbank.com) — somente no host configurado |
| Banco Aurora **(modo HTTP base, sem overlay)** | http://localhost:8080 |
| Grafana — dashboards | [http://localhost:3001](http://localhost:3001) |
| Prometheus — alvos e métricas | [http://localhost:9090/targets](http://localhost:9090/targets) |
| Zabbix — monitoramento | [http://localhost:8082](http://localhost:8082) |

As portas publicadas permanecem vinculadas ao loopback do computador por padrão; por isso, esses endereços não ficam automaticamente acessíveis pelo celular ou por outros dispositivos da rede.

Para entrar na aplicação de demonstração, use uma conta fictícia, por exemplo:

- **Usuário:** `cliente1`
- **Senha:** `teste123`

Use somente os dados fictícios do laboratório. O Pix e os pagamentos são simulados e não movimentam dinheiro real.

### Parar a aplicação sem apagar os dados

Para parar e remover os containers e redes desta stack, preservando os volumes persistidos, execute:

~~~bash
sudo docker compose \
  -p cj-project-main-local \
  --env-file infra/.env \
  -f infra/docker-compose.yml \
  down
~~~

Para subir novamente no **modo HTTPS local**, use `bash scripts/up-cjbank-local.sh`. A repetição do `up -d --build` da etapa 4 aplica-se ao **modo HTTP base** apenas. **Não adicione `-v` ao comando `down` a menos que queira apagar os volumes e os dados persistidos**, incluindo os dados do banco e o histórico da stack de observabilidade.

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
- Grafana provisiona automaticamente três dashboards (Visão Geral, Disponibilidade dos Serviços e Transações Bancárias) na pasta Banco Aurora e os datasources Prometheus, Loki e Zabbix; basta iniciar o Compose.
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
