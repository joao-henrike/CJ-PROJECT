# Índice anterior — registro histórico

> Conteúdo original do centro de documentação preservado; prefira o [índice atual](../../README.md).

# CJ Bank — Centro de documentação técnica

> **Revisão documental:** 16/11/2026 — HTTPS local e domínio `cjbank.com` validados no Debian pelo operador, com limitações registradas. As seções históricas de 03/11 e 29/10 continuam preservadas. O código e o Compose são a referência da configuração; sucesso do `curl` não comprova login interativo.

## Instalação em outro computador (Kali/Debian)

**Antes de iniciar o Docker pela primeira vez:** siga [Instalação do CJ-BANK em outro PC — HTTPS e domínio local](../../INSTALL_HTTPS_NEW_PC.md). **Obrigatório: copiar todo `infra/.env.example` para `infra/.env` e gerar automaticamente as credenciais com o bloco do guia, antes de chamar `up-cjbank-local.sh`.** O instalador HTTPS não cria `.env` nem preenche senhas. O guia verifica Docker/Compose 2.24+, segredos do `infra/.env`, branch `main` ou `feat/cj-motion-system-2026-11-13`, preservação de alterações de rede/volumes, `tls-edge`, porta interna `8082`, CA e Firefox. O uso de outra branch pode explicar scripts HTTPS ausentes; não troque de branch nem sobrescreva o Compose sem revisar `git status`.

## Mapa mestre: todos os componentes, versões e configurações da main

Esta é a porta de entrada da documentação integral da **branch `main`**. Os itens abaixo apontam para arquivos rastreáveis e distinguem **configuração declarada**, **implementação** e **validação operacional**:

| Documento novo | Conteúdo auditável |
| --- | --- |
| [Inventário integral dos arquivos da main](../../INVENTARIO_ARQUIVOS_MAIN.md) | 381 arquivos do snapshot Git auditado em 16/11/2026 (a documentação evolui com cada commit), incluindo os catálogos, caminhos, tamanhos, SHAs e finalidade |
| [Versões de todas as tecnologias e dependências](../../VERSOES_DEPENDENCIAS_MAIN.md) | Docker base/overlays e Dockerfiles, Python/pins, 649 entradas npm lock, Actions |
| [Mapa total de componentes e configurações](../../MAPA_COMPONENTES_CONFIGURACOES_MAIN.md) | 23 serviços, redes, volumes, portas, envs, overlays, segurança, aplicação |
| [HTTP/API e MariaDB](../../API_FLUXOS_DADOS_MAIN.md) | 46 rotas declaradas, 16 tabelas com colunas/constraints, fluxos e autenticação |
| [Módulos de código — arquivo por arquivo](../../CATALOGO_MODULOS_APLICACAO_MAIN.md) | 186 módulos e manifests de aplicação com finalidade e conexão entre camadas |
| [Observabilidade, dashboards e MITRE](../../OBSERVABILIDADE_DETALHADA_MAIN.md) | 27 painéis, PromQL, alertas, Zabbix templates, correlação ATT&CK |
| [CI, testes e operação](../../CI_TESTES_OPERACAO_MAIN.md) | Jobs, scripts, efeitos de testes, comandos seguros |
| [Auditoria e lacunas](../../AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16.md) | Critérios de evidência, limitações, incoerências e verificações pendentes |
| [Instalar em outro PC com HTTPS](../../INSTALL_HTTPS_NEW_PC.md) | Dependências, branches, DNS, certificados e troubleshooting |

**Atualização obrigatória:** quando mudar versão, imagem, rede, API, schema ou datasource, atualize o documento da área, referencie o commit, execute a verificação pertinente e registre o que ainda é apenas configuração. **Não interpretar o inventário estático como execução completa.**

## Navegação por infraestrutura, banco, scripts e exporters

Para localizar a configuração **no próprio diretório do projeto**, use:

- [Infra — Docker Compose, overlays HTTPS/security, redes e variáveis](../../../infra/README.md)
- [Banco de dados — MariaDB e PostgreSQL Zabbix](../../../db/README.md) · [MariaDB e scripts de bootstrap](../../../db/mariadb/README.md)
- [Scripts — inicialização, CA, testes, validação e migrações](../../../scripts/README.md)
- [Kubernetes — manifests experimentais e dependências faltantes](../../../k8s/README.md)
- [Exporters — Node Exporter e cAdvisor](../../../monitoring/exporters/README.md)
- [GitHub Actions e Dependabot](https://github.com/joao-henrike/CJ-PROJECT/blob/96ea8ab5cb453da3a569cdac5977caeaf1e63b42/.github/README.md) · [Banner e imagens](../../../assets/README.md) · [Registro de evidências](../../../evidence/README.md)
- [Runbooks de operação](../../runbooks/README.md) e [playbooks de incidentes](../../playbooks/README.md)

**A fonte operacional atual é Docker Compose.** Kubernetes e receptor MITRE são optativos/declarativos; documentação de configuração não comprova que estão ativados.

## Comece aqui: HTTPS local atual

A entrada web personalizada de laboratório é **`https://cjbank.com`**, resolvida para `127.0.0.1` **apenas no Debian configurado**, com HTTPS na porta **443** e CA privada local confiada pelo sistema. Para iniciar, rode `bash scripts/up-cjbank-local.sh` na raiz do projeto (sem `sudo` no comando principal) e para validar siga o [procedimento comprovado de HTTPS](../../HTTPS_LOCAL_CJBANK.md). O modo anterior `https://localhost:8443` e o modo HTTP base `http://localhost:8080` são **alternativas de configuração**, não URLs simultâneas garantidas.

**Resultado confirmado:** cadeia/hostname TLS válidos e HTTP 200 em `/`, `/login.html` e health checks Auth, Accounts e Payments. **Pendente:** login interativo e dashboard no Firefox no domínio novo, mobile/NFC, alta disponibilidade, auditoria de produção. Nunca exponha o laboratório na Internet.

## Cadastro: OTP por e-mail e validação de telefone

- [**Cadastro seguro: arquitetura, endpoints, SMTP e migração**](../../EMAIL_VERIFICATION_SMTP.md) — OTP de seis dígitos, TTL de 10 min, 5 tentativas, cooldown 60 s, armazenamento HMAC-SHA256 e onboarding com `cadastro.html`.
- [Auth Service](../../../apps/backend/auth-service/README.md), [Tela de cadastro](../../../apps/frontend/PAGINAS_E_CONTRATOS.md) e [migrador MariaDB](../../../scripts/migrate-email-signup.sh).
- **SMS:** validação de formato E.164 já prevista; verificação real por SMS permanece opcional e não está habilitada por padrão.

## Runbooks, playbooks e documentação por componente

**Operação planejada:** [Índice dos 12 runbooks](../../runbooks/README.md) — inicialização diária, atualização e rollback, HTTPS, observabilidade, backup/restore, Zabbix, segredos, mobile/NFC, validação e versões.

**Resposta a falhas/incidentes:** [Índice dos 12 playbooks](../../playbooks/README.md) — HTTP 500 no frontend, web indisponível, MariaDB, autenticação, transações fictícias, Grafana, Alloy/Loki, Alertmanager, Zabbix, mobile, recuperação de dados e resposta a incidente de segurança.

**Páginas detalhadas nos próprios diretórios:**

| Área | Documentação de cada componente |
| --- | --- |
| Apps | [Mapa Apps](../../../apps/README.md) · [Frontend](../../../apps/frontend/README.md) · [telas e contratos](../../../apps/frontend/PAGINAS_E_CONTRATOS.md) · [Auth](../../../apps/backend/auth-service/README.md) · [Accounts](../../../apps/backend/accounts-api/README.md) · [Payments](../../../apps/backend/payments-service/README.md) · [Backend compartilhado](../../../apps/backend/common/README.md) |
| Borda | [Firewall](../../../apps/firewall/README.md) · [Gateway](../../../apps/gateway/README.md) · [TLS-edge](../../../apps/tls-edge/README.md) |
| Logs | [Logging](../../../logging/README.md) · [Alloy](../../../logging/alloy/README.md) · [Loki](../../../logging/loki/README.md) |
| Métricas | [Prometheus](../../../monitoring/prometheus/README.md) · [Alertmanager](../../../monitoring/alertmanager/README.md) · [Grafana](../../../monitoring/grafana/README.md) |
| Zabbix/MITRE | [Zabbix](../../../monitoring/zabbix/README.md) · [MITRE ATT&CK](../../../monitoring/mitre/README.md) |
| Infraestrutura e dados | [Compose, perfis e redes](../../../infra/README.md) · [MariaDB](../../../db/mariadb/README.md) |
| Serviços opcionais | [Mobile](../../../apps/mobile/README.md) · [Autoscaler](../../../apps/autoscaler/README.md) · [Load generator](../../../apps/load-generator/README.md) · [Portal legado](../../../apps/portal/README.md) |

As páginas documentam o comportamento e as versões **declarados no repositório**; execução real, integridade dos dados, disponibilidade e importação de painéis precisam ser demonstradas no host. **Nunca executar comandos de limpeza de volumes para corrigir incidentes.**

## Como navegar

| Documento | O que cobre | Fonte técnica primária |
| --- | --- | --- |
| [Instalação em outro computador — DNS, HTTPS e branches](../../INSTALL_HTTPS_NEW_PC.md) | Pré-requisitos, `.env`, atualização/importação de arquivos, certificados, porta 443, diagnósticos e segurança sem apagar dados | `main`, `feat/cj-motion-system-2026-11-13`, `scripts/up-cjbank-local.sh` |
| [HTTPS local cjbank.com — operação e evidências](../../HTTPS_LOCAL_CJBANK.md) | Script de entrada, teste automático `scripts/test-cjbank-local.sh`, topologia TLS, renovação, resolução local, validações OpenSSL/curl/Firefox, Zabbix e troubleshooting | `scripts/up-cjbank-local.sh`, `scripts/up-https.sh`, `scripts/trust-dev-ca.sh` |
| [HTTPS e CA para web/mobile](../../MOBILE_HTTPS_CA.md) | Modos de TLS, CA local versus pública, dispositivos móveis e segurança da borda | `infra/docker-compose.https.yml`, `scripts/dev-ca.sh` |
| [Instalação e testes — guia consolidado](../../INSTALLATION_AND_TEST_HISTORY.md) | Clone, segredos locais, Compose, Grafana, rede, backend, E2E e auditoria extrema | `infra/`, `scripts/`, `monitoring/` |
| [Modernização WEB e MOBILE — 22 referências](../../FRONTEND_REDESIGN_REFERENCES.md) | 8 sites web originais + 14 apps mobile, fontes oficiais, comparação de UX e plano futuro | `apps/frontend/`, sites indicados |
| [Histórico de decisões e continuidade](../../PROJECT_DECISIONS_HISTORY.md) | Evidências da integração Grafana e decisões para próximos trabalhos | `main`, GitHub Actions |
| [Arquitetura atual](../../ARCHITECTURE_CURRENT.md) | Diagramas, serviços, redes, portas, réplicas, modos de operação e limites | `infra/docker-compose.yml`, Nginx |
| [Catálogo de serviços e APIs](../../SERVICES_AND_CONTRACTS.md) | Responsabilidades, rotas, schema e fluxos do ledger | `apps/backend`, `db/mariadb` |
| [Operações e recuperação](../../OPERATIONS_RUNBOOK.md) | Inicialização, health checks, backup/restauração segura, diagnóstico | `infra/`, `scripts/` |
| [Segurança e fronteiras de confiança](../../SECURITY_BOUNDARIES.md) | Segredos, superfícies expostas, proteção e riscos residuais | `security/`, `apps/firewall/` |
| [Observabilidade e alertas](../../OBSERVABILITY_CURRENT.md) | Prometheus, Grafana, Loki, Alloy, Zabbix e limitações | `monitoring/`, `logging/` |
| [Validação, evidências e lacunas](../../VALIDATION_MATRIX.md) | O que é automatizado, o que já foi observado, o que ainda não foi provado | `.github/workflows/ci.yml`, `scripts/` |
| [Implantação e Kubernetes](../../DEPLOYMENT_MODES.md) | Compose atual, perfis opcionais e manifests de referência | `infra/`, `k8s/` |
| [Arquitetura em draw.io](../../diagrams/README.md) | Desenho editável multipágina, estilo escuro semelhante à referência | Componentes e redes acima |

## Documentação detalhada preexistente — preservada

- [README principal](../../../README.md): instalação guiada, visão geral e comandos.
- [Arquitetura histórica detalhada](../../architecture.md): topologia e contratos.
- [Backend Python](../../../apps/backend/README.md): design e testes do backend.
- [Frontend](../../../apps/frontend/README.md) e [Mobile](../../../apps/mobile/README.md).
- [Firewall](../../../apps/firewall/README.md) e [Autoscaler](../../../apps/autoscaler/README.md).
- [Segurança](../../../security/README.md), [Monitoramento](../../../monitoring/README.md) e [Zabbix](../../../monitoring/zabbix/README.md).
- [API Pix](../../pix-api.md), [Migração do backend](../../backend-python-migration.md), [Incidente simulado](../../incidente-simulado.md), [Kubernetes](../../kubernetes-migration.md), [Validação 29/10/2026](../../validation-2026-10-29.md).

## Regras de interpretação

1. **Declarado no código ≠ comprovado em runtime.** Variáveis, réplicas e testes definidos no repositório não asseguram resultado no host.
2. **Main Compose é a implantação de referência.** `k8s/` é experimental/de migração; `apps/portal/` permanece no repositório, mas não é serviço ativo da stack principal.
3. **Simulação bancária.** O ledger, Pix, cartões, MFA e NFC representam laboratório, sem integração com SPI/DICT, EMV ou dinheiro real.
4. **Sem AWS no CJ-PROJECT.** O exemplo de layout CloudStart não é evidência de ECS, ALB, ECR, RDS ou VPC neste projeto.
5. **Não confundir evidência local com CI integral.** Os logs de HTTPS/DNS local confirmados em 14/11 não comprovam sucesso da suíte completa, login no Firefox ou produção. Veja [validação](../../VALIDATION_MATRIX.md).
6. **Domínio não registrado.** `cjbank.com` é um mapeamento em `/etc/hosts`, não propriedade pública do CJ-PROJECT. Segurança TLS fica restrita ao computador que confia na CA privada.

## Manutenção

Quando mudar uma interface/porta/rede, atualize primeiro o código/configuração e depois as tabelas de arquitetura, contratos, runbook e, quando apropriado, os arquivos `.drawio` (os desenhos legados ainda podem mostrar o modo HTTP). Use `docker compose --env-file infra/.env -f infra/docker-compose.yml config` para comparar a configuração resolvida com o desenho; **não** coloque senhas, tokens, dados reais ou dump de banco na documentação.
