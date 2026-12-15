<p align="center">
  <img src="assets/readme/cj-bank-master.svg" alt="CJ BANK" width="100%" />
</p>

<p align="center">
  <img src="assets/readme/engineering.svg" width="100%" alt="CJ BANK — Engenharia bancária. Do código à operação." />
</p>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/readme/signal-static.svg" />
    <img src="assets/readme/signal.gif" width="100%" alt="" />
  </picture>
</p>

# CJ BANK

> **English overview for engineering reviewers:** CJ Bank is an academic distributed banking simulation, not a production banking service. It uses three Python/FastAPI APIs, MariaDB transactional state, a Docker Compose topology with six networks, authentication and authorization controls, and an observability stack with 42 configured Grafana panels and ten Prometheus rules. The architecture explores atomic financial operations, idempotency, concurrency controls, network segmentation and experimental post-quantum cryptography. These counts describe versioned configuration, not measured production throughput or availability.
>
> **Review path:** [Architecture](docs/arquitetura/README.md) · [Transactional integrity](docs/dados/integridade-transacional.md) · [Threat model](docs/seguranca/modelo-de-ameacas.md) · [Observability](docs/observabilidade/README.md) · [Documentation](docs/README.md). The detailed Portuguese documentation below is retained.

**Plataforma bancária de simulação, sistemas distribuídos e governança em cibersegurança.**

<p align="center">

[**Instalação**](#começar) · [**Arquitetura**](#arquitetura) · [**Funcionalidades**](#funcionalidades) · [**Segurança**](#cibersegurança-e-criptografia-pós-quântica)<br/>
[**Escalabilidade**](#concorrência-paralelismo-e-escalabilidade) · [**Observabilidade**](#observabilidade-e-sre) · [**CI/CD**](#qualidade-testes-e-cicd) · [**Documentação**](#central-de-documentação) · [**Estrutura**](#estrutura-completa-do-repositório)

</p>

Projeto acadêmico de um banco fictício que integra frontend web e aplicativo móvel, APIs Python/FastAPI, infraestrutura Docker, banco transacional MariaDB, segurança, observabilidade e escalabilidade. O objetivo é demonstrar o ciclo de vida de uma arquitetura de software: desenvolvimento, deploy, operação, testes e recuperação.

> **Laboratório:** todos os clientes, saldos, Pix e pagamentos são simulados. Não há integração com SPI/DICT do Banco Central nem dinheiro real. Não é um produto bancário de produção.

## Funcionalidades

| Área | Recursos |
| --- | --- |
| Banco simulado | Contas, saldo, extrato, transferências, Pix fictício, cartões virtuais, pagamentos e agendamentos |
| Identidade | Cadastro com OTP por e-mail, login, sessão JWT, MFA e console gerencial; OAuth quando configurado |
| Segurança | HTTPS com CA local, firewall Nginx, hardening, autorização por titular e PQC experimental |
| Escalabilidade | APIs assíncronas, réplicas configuráveis, pools, admissão, fila durável e autoscaler de host opcional |
| Observabilidade | Prometheus, Grafana, Zabbix, Loki, Alloy, Alertmanager e exporters |
| Qualidade | Testes unitários, integração isolada, validação TLS, CI e procedimentos operacionais |

## Arquitetura

<p align="center">
  <img src="assets/readme/architecture.svg" width="100%" alt="Arquitetura lógica: clientes web/mobile, TLS Edge, firewall, gateway, frontend, APIs, MariaDB e observabilidade." />
</p>

Cliente web/mobile → TLS Edge → Firewall HTTP → Gateway → serviços de aplicação. Auth e Accounts utilizam MariaDB; Payments delega ao Accounts. A observabilidade acompanha o comportamento dos serviços.

[Diagrama original de referência](docs/diagrams/arquitetura-geral.svg)

[Atlas de 12 diagramas editáveis](docs/diagrams/README.md) · [Topologia e dependências](docs/arquitetura/README.md)


## O projeto em números

<p align="center">
  <b>3 APIs Python</b> &nbsp;·&nbsp; <b>2 réplicas por serviço (padrão)</b> &nbsp;·&nbsp; <b>6 redes Docker</b><br/>
  <b>5 dashboards Grafana</b> &nbsp;·&nbsp; <b>42 painéis</b> &nbsp;·&nbsp; <b>10 regras Prometheus</b>
</p>

Indicadores extraídos das configurações versionadas. Não são medições de disponibilidade ou capacidade em produção.

## Experiência digital

| Jornada | Funcionalidades de laboratório |
| --- | --- |
| Visão pública | Landing page, identidade CJ BANK, navegação responsiva e motion acessível |
| Cadastro | Verificação de e-mail por OTP; SMTP externo quando configurado |
| Área do cliente | Dashboard, saldo, extrato e consulta de transações |
| Movimentações | Transferências, Pix fictício, pagamentos e agendamentos |
| Cartões | Cartões virtuais de laboratório, controle de status e pagamentos simulados |
| Identidade e perfil | Senha, sessão, MFA, OAuth Google opcional e dados pessoais |
| Área gerencial | Console administrativo, papéis e autorização segregados |
| Mobile | Expo / React Native, adaptação de rede HTTPS e fluxos NFC de laboratório |

[Frontend](apps/frontend/README.md) · [Telas e contratos](apps/frontend/PAGINAS_E_CONTRATOS.md) · [Mobile](apps/mobile/README.md) · [Console gerencial](docs/aplicacao/console-gerencial.md)

## Microsserviços e infraestrutura

| Componente | Responsabilidade | Código e configuração |
| --- | --- | --- |
| TLS Edge | Terminação HTTPS; modo híbrido opcional | [tls-edge](apps/tls-edge/README.md) |
| Firewall | Políticas HTTP, limites e controle de entrada | [firewall](apps/firewall/README.md) |
| Gateway e standby | Proxy reverso e encaminhamento às réplicas | [gateway](apps/gateway/README.md) |
| Frontend | Express e páginas web | [frontend](apps/frontend/README.md) |
| Auth Service | Login, cadastro e identidade | [auth-service](apps/backend/auth-service/README.md) |
| Accounts API | Ledger, contas, Pix, cartões, filas e comprovantes | [accounts-api](apps/backend/accounts-api/README.md) |
| Payments Service | Pagamentos, delegação ao Accounts API | [payments-service](apps/backend/payments-service/README.md) |
| Biblioteca comum | ASGI, DB, autenticação, logging, testes e métricas | [common](apps/backend/common/README.md) |
| MariaDB 11.4 | Fonte transacional de verdade | [db/mariadb](db/mariadb/README.md) |
| PostgreSQL 16 | Banco específico do Zabbix | [Zabbix](monitoring/zabbix/README.md) |
| Autoscaler e gerador | Escala opcional e tráfego sintético de laboratório | [autoscaler](docs/escalabilidade/autoscaling.md) · [gerador](apps/load-generator/README.md) |

A implantação principal usa Docker Compose. Os perfis mobile, autoscaler legado e o overlay PQC são opcionais. Kubernetes é referência, não deploy automático.

<details>
<summary><strong>Topologia, persistência e modos de implantação</strong></summary>

| Camada | Elementos |
| --- | --- |
| Redes | client_net, edge_net, bank_net, data_net, observability_net, zabbix_net |
| Banco | Volume MariaDB e volume PostgreSQL do Zabbix separados |
| Telemetria | Volumes de Prometheus, Grafana, Loki e Alloy |
| Compose base | Serviços, redes, imagens, health checks e volumes |
| HTTPS | TLS Edge e remoção de publicação direta do firewall |
| Hardening | Restrições de contêiner, recursos e permissões |
| PQC | Overlay opcional da configuração TLS |
| Testes | Compose isolado com MariaDB descartável |

[Arquitetura de redes](docs/arquitetura/redes-e-portas.md) · [Infraestrutura](infra/README.md) · [Modos de deploy](docs/instalacao/modos-de-deploy.md) · [Persistência](docs/dados/persistencia.md)

</details>

## Engenharia de transações

<p align="center">
  <img src="assets/readme/transaction-flow.svg" width="100%" alt="Fluxo ilustrativo de transação autorizada, validação, ledger e comprovante" />
</p>

O Accounts API concentra a responsabilidade pelo ledger. Operações financeiras consultam e alteram o estado de forma transacional; o Payments Service delega as movimentações ao Accounts API, sem criar um segundo ledger.

- Valores e autorizações validados no backend.
- Locks de contas em ordem estável e alteração atômica de débito/crédito.
- Idempotência quando a chave aplicável é enviada; repetição incompatível é rejeitada.
- Agendamentos persistentes, com reserva de saldo e processamento por worker.
- Comprovante de transação e atestação ML-DSA opcional, separada da operação financeira.

[Integridade transacional](docs/dados/integridade-transacional.md) · [Dicionário de dados](docs/dados/dicionario-de-dados.md) · [Pix](docs/aplicacao/pix.md) · [Agendamentos](docs/aplicacao/agendamentos.md)

<details>
<summary><strong>Principais contratos HTTP</strong></summary>

Rotas no gateway; as proteções e os requisitos de cada endpoint são descritos nos contratos.

| Método e rota | Domínio |
| --- | --- |
| POST /api/auth/login | Autenticação |
| POST /api/auth/signup/start | Início de cadastro |
| POST /api/auth/signup/verify | Verificação de cadastro |
| GET /api/accounts/balance/me | Saldo |
| GET /api/accounts/transactions | Extrato |
| POST /api/accounts/transfers | Transferência fictícia |
| GET /api/accounts/pix/keys | Chaves Pix de laboratório |
| POST /api/accounts/pix/transfers | Pix fictício |
| GET /api/accounts/cards | Cartões virtuais |
| POST /api/payments/create | Pagamentos simulados |
| GET /api/accounts/pqc/receipt-key | Chave pública de atestação opcional |
| GET /api/accounts/transactions/{id}/signed-receipt | Comprovante assinado opcional |

[Catálogo de APIs](docs/referencia/catalogo-de-apis.md) · [Contratos de serviços](docs/aplicacao/contratos-de-servicos.md)

</details>

## Cibersegurança e criptografia pós-quântica

<p align="center">
  <img src="assets/readme/security-flow.svg" width="100%" alt="Diagrama ilustrativo de TLS, firewall, autenticação e atestação pós-quântica" />
</p>

| Controle | Estado declarado |
| --- | --- |
| HTTPS | CA local e terminação TLS; validação de nome e confiança |
| Controle de entrada | Nginx, políticas HTTP e limites de requisições |
| Identidade | bcrypt, JWT HS256, OTP, MFA e papéis conforme o fluxo |
| Autorização | Titularidade e segregação de operações administrativas |
| Hardening | Usuário não root nas APIs, restrições e filesystem somente leitura onde configurado |
| Segredos | Configuração local não versionada; rotação e backup controlados |
| ML-KEM-768 | Selftest real e configuração de troca híbrida opcional |
| ML-DSA-65 | Assinatura e verificação de comprovantes autorizados, opt-in |
| X25519MLKEM768 | Preferência de grupo híbrido TLS 1.3; handshake a comprovar |
| Auditoria | Métricas de assinatura, logs e testes de autorização |

**Limites:** PQC experimental, certificado e CA ainda RSA, fallback clássico possível, sem mTLS interno, E2EE ou custódia KMS/HSM completos. O comprovante atesta a visão do servidor na consulta, não o consentimento do cliente no momento do commit. Sem alegações de certificação.

[Segurança](docs/seguranca/README.md) · [PQC](docs/seguranca/criptografia-pos-quantica.md) · [Modelo de ameaças](docs/seguranca/modelo-de-ameacas.md) · [Segredos](docs/seguranca/gerenciamento-de-segredos.md)

## Concorrência, paralelismo e escalabilidade

<p align="center">
  <img src="assets/readme/scaling-flow.svg" width="100%" alt="Diagrama ilustrativo de réplicas, pools, filas e autoscaler" />
</p>

| Recurso | Configuração padrão / comportamento |
| --- | --- |
| Réplicas | 2 de frontend, Auth, Accounts e Payments |
| Servidor | FastAPI e Uvicorn, I/O assíncrono |
| Admissão | 64 requisições simultâneas por réplica backend |
| Pool MariaDB | Até 8 conexões por réplica Auth/Accounts |
| Espera de pool | 2 s para aquisição, configurável |
| Fila de agendamentos | Um job por transação; batch 20 e polling 5 s |
| Cache HTTP | Assets públicos: 300 s e revalidação; HTML revalidado |
| Autoscaler no host | Simulação por padrão; verifica métricas, saúde, memória e orçamento de conexões |
| Índices SQL | Candidatos para extrato filtrado e agendamentos; ganho depende de medição |

Não confundir concorrência configurada com RPS sustentado. Redis e alta disponibilidade real do MariaDB ainda não estão implantados.

[Concorrência](docs/escalabilidade/concorrencia.md) · [Fila e workers](docs/escalabilidade/filas-e-workers.md) · [Autoscaling](docs/escalabilidade/autoscaling.md) · [Capacidade](docs/escalabilidade/capacidade-e-desempenho.md)

## Observabilidade e SRE

<p align="center">
  <img src="assets/readme/telemetry-flow.svg" width="100%" alt="Fluxos de métricas, logs, Zabbix, alertas e Grafana" />
</p>

| Sistema | Responsabilidade |
| --- | --- |
| Prometheus | Coleta de métricas, descoberta DNS por réplica para frontend e APIs, regras de alerta |
| Grafana | Visualização e provisionamento de dashboards |
| Zabbix | Monitoramento MariaDB por Agent 2, PostgreSQL dedicado |
| Alloy | Descoberta e coleta dos logs Docker |
| Loki | Armazenamento e consulta de logs |
| Alertmanager | Agrupamento e roteamento de alertas |
| Node Exporter e cAdvisor | Recursos do host e contêineres |
| MITRE ATT&CK | Enriquecimento opcional de alertas; não implantação automática |

### Dashboards Grafana

| Dashboard | Painéis | Objetivo |
| --- | ---: | --- |
| [Visão geral](docs/observabilidade/dashboards/visao-geral.md) | 9 | Saúde, volume, latência, recursos e logs |
| [Disponibilidade](docs/observabilidade/dashboards/disponibilidade.md) | 10 | Serviços e respostas HTTP |
| [Transações](docs/observabilidade/dashboards/transacoes.md) | 8 | Transferências, pagamentos e resultado |
| [Segurança pós-quântica](docs/observabilidade/dashboards/seguranca-pos-quantica.md) | 5 | Estado, volume, erros e disponibilidade do assinador |
| [Capacidade](docs/observabilidade/dashboards/capacidade.md) | 10 | RPS, P95, admissão, pool, réplicas e workers |
| **Total** | **42** | Painéis versionados |

<details>
<summary><strong>Métricas e alertas de engenharia</strong></summary>

| Sinal | Interpretação |
| --- | --- |
| up | Saúde do scrape; não prova readiness de negócio |
| bank_http_requests_total | Contador de requisições |
| bank_http_request_duration_seconds | Histograma de latência |
| bank_http_inflight_requests | Requisições admitidas em execução |
| bank_db_pool_in_use | Conexões ocupadas |
| bank_db_pool_timeouts_total | Timeouts na aquisição |
| bank_scheduled_jobs_processed_total | Agendamentos contabilizados pelos workers |
| cjbank_pqc_receipts_total | Resultados de assinatura |

Regras incluem indisponibilidade, falhas HTTP, latência, CPU, falhas de transferência, autenticação, assinatura PQC e saturação. Consulte as dez regras reais em [alert-rules.yml](monitoring/prometheus/alert-rules.yml). Não interpretar ausência de série como ausência de falha.

</details>

[Central de observabilidade](docs/observabilidade/README.md) · [Catálogo de métricas](docs/observabilidade/catalogo-de-metricas.md) · [Catálogo de alertas](docs/observabilidade/catalogo-de-alertas.md) · [Runbook](docs/runbooks/OBSERVABILIDADE.md)

## Qualidade, testes e CI/CD

<p align="center">
  <img src="assets/readme/delivery-flow.svg" width="100%" alt="Fluxo ilustrativo de CI, testes, imagens, contratos mobile e evidências" />
</p>

| Área | Verificação versionada |
| --- | --- |
| Configuração | Compose, Nginx, YAML, links e inventário documental |
| Backend | Testes unitários e integração com MariaDB descartável |
| Runtime | Imagens, importações como usuário não root e primitivas PQC |
| Frontend e mobile | Contratos, acessibilidade, lógica NFC e build |
| Observabilidade | JSON Grafana, provisionamento, Alloy e bootstrap Zabbix |
| Dependências | Auditoria de pacotes e configuração de Dependabot |

Os resultados devem ser conferidos por SHA na aba [Actions](https://github.com/joao-henrike/CJ-PROJECT/actions). A presença de testes não comprova aprovação recente, homologação ou disponibilidade.

[CI e testes](docs/qualidade/README.md) · [Matriz de validação](docs/qualidade/matriz-de-validacao.md) · [Evidências](evidence/README.md)

## Operação, continuidade e governança

| Cenário | Material |
| --- | --- |
| Instalar ou atualizar | [Instalação completa](docs/instalacao/instalacao-completa.md) · [Deploy](docs/runbooks/DEPLOY_ATUALIZACAO.md) |
| Operar diariamente | [Rotina operacional](docs/runbooks/OPERACAO_DIARIA.md) |
| Recuperar dados | [Backup e restauração](docs/runbooks/BACKUP_RESTAURACAO.md) |
| Gerenciar acesso | [Acessos e segredos](docs/runbooks/ACESSOS_E_SEGREDOS.md) |
| Conferir ledger | [Reconciliação](docs/runbooks/RECONCILIACAO_TRANSACOES.md) |
| Validar stack | [Ponta a ponta](docs/runbooks/VALIDACAO_PONTA_A_PONTA.md) |
| Responder a falhas | [Playbooks](docs/playbooks/README.md) |
| Investigar incidente | [Resposta a incidentes](docs/playbooks/INCIDENTE_SEGURANCA.md) |

O projeto preserva procedimentos de triagem, recuperação, conclusão e registro de evidências. A operação deve manter dados de laboratório, confidencialidade e integridade.

## Tecnologias

| Camada | Stack |
| --- | --- |
| Experiência digital | JavaScript · Express · Expo / React Native |
| APIs e domínio | Python · FastAPI · Uvicorn |
| Dados | MariaDB · PostgreSQL (Zabbix) |
| Infraestrutura e borda | Docker Compose · Nginx |
| Observabilidade | Prometheus · Grafana · Zabbix · Loki · Alloy · Alertmanager |
| Qualidade e entrega | GitHub Actions · Testes automatizados |

Stack completa: Python · FastAPI · Uvicorn · JavaScript · Express · Expo/React Native · Nginx · MariaDB · PostgreSQL (Zabbix) · Docker Compose · Prometheus · Grafana · Zabbix · Loki · Alloy · GitHub Actions. Kubernetes é referência, não implantação automática.

## Começar

**Primeira instalação:** siga o [tutorial completo para Debian/Kali](docs/instalacao/instalacao-completa.md). Ele inclui requisitos, criação segura do ambiente, HTTPS, scripts, SMTP opcional, validações e recuperação. Não inicie uma instalação nova sem preparar o ambiente.

**Instalação existente:** a partir da raiz do clone, com a configuração preservada:

~~~bash
git pull --ff-only origin main
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh
~~~

Para PQC experimental, após preparar o ambiente, consulte [criptografia pós-quântica](docs/seguranca/criptografia-pos-quantica.md) e use o script específico. Não regenere o .env nem apague volumes.

O endereço recomendado é https://cjbank.com no host local configurado pelo instalador. Acesso e portas dependem do modo ativo.

## Acesso HTTPS em LAN autorizada

[Modo LAN do frontend original com DNS dedicado](docs/instalacao/lan-https.md). Opt-in, apenas dispositivos de teste em rede isolada, sem alterar DNS geral ou expor serviços pela internet.

## Publicação web opcional

[Vitrine acadêmica pública com HTTPS gratuito e sem domínio comprado](docs/instalacao/publicacao-web.md). Modo Docker isolado de apresentação, com containers public-showcase e cloudflared; sem acesso às APIs, login, dados ou monitoramento privados. Execute `sudo bash scripts/public-web.sh start` na raiz do clone. A demonstração interativa remota permanece no roadmap.

## Central de documentação

A documentação é organizada por responsabilidade. O código, manifests, schema SQL e configurações versionadas prevalecem sobre textos datados. O CJ Bank é um laboratório acadêmico fictício, não um banco real. Diferencie declarado no repositório, implementado, testado em CI e observado em runtime.

| Área | Conteúdo |
| --- | --- |
| [Instalação](docs/instalacao/README.md) | requisitos; instalacao completa; configuracao env; novo computador; https local |
| [Arquitetura](docs/arquitetura/README.md) | arquitetura geral; microsservicos; redes e portas; fluxo de requisicoes; dependencias |
| [Aplicação](docs/aplicacao/README.md) | backend; contratos de servicos; frontend web; mobile; auth service |
| [Dados](docs/dados/README.md) | mariadb; postgresql zabbix; modelo entidade relacionamento; dicionario de dados; integridade transacional |
| [Segurança](docs/seguranca/README.md) | modelo de ameacas; hardening; firewall; autenticacao e autorizacao; mfa |
| [Escalabilidade](docs/escalabilidade/README.md) | concorrencia; evolucao; paralelismo; load balancing; autoscaling |
| [Observabilidade](docs/observabilidade/README.md) | arquitetura; manual; catalogo de telemetria; prometheus; grafana |
| [Operação](docs/operacao/README.md) | manual operacional; inicializacao; atualizacao; manutencao; troubleshooting |
| [Qualidade](docs/qualidade/README.md) | ci cd; testes unitarios; testes integracao; testes e2e; testes seguranca |
| [Referência técnica](docs/referencia/README.md) | catalogo de apis; catalogo de modulos; inventario de arquivos; catalogo de configuracoes; versoes e dependencias |
| [Histórico](docs/historico/README.md) | decisoes arquiteturais; changelog; decisoes / 2026 11 16 criptografia; decisoes / 2026 10 29 arquitetura; migracoes / backend python |
| [Roadmap](docs/roadmap/README.md) | melhorias planejadas; alta disponibilidade; evolucao pos quantica; redesign frontend |
| [Runbooks](docs/runbooks/README.md) | Procedimentos controlados de operação |
| [Playbooks](docs/playbooks/README.md) | Diagnóstico e resposta a incidentes |
| [Diagramas](docs/diagrams/README.md) | Diagramas editáveis e visuais |
| [Evidências](evidence/README.md) | Resultados de execução e critérios de registro |
| [GitHub Actions e Dependabot](.github/CI.md) | CI, qualidade e dependências |

### Regras de manutenção

- Manuais de componentes próximos ao código complementam a documentação central; não duplicar tutoriais extensos.
- Documentos anteriores foram reorganizados, com páginas de encaminhamento e registro original preservado. Consulte [histórico](docs/historico/README.md).
- Não versionar segredos, bancos, tokens, certificados privados ou evidências contendo dados pessoais.
- Atualizar a árvore de arquivos com o gerador antes de publicar novas mudanças; a CI verifica inventário e links.

<details>
<summary>Wiki opcional — documentação para publicação futura</summary>

A documentação oficial está na pasta `docs/`. A geração da Wiki nativa permanece opcional: [guia](docs/wiki/README.md).

</details>

### Acesso direto aos manuais principais

- [Instalação completa](docs/instalacao/instalacao-completa.md) · [HTTPS local](docs/instalacao/https-local.md) · [Configuração de ambiente](docs/instalacao/configuracao-env.md)
- [Arquitetura geral](docs/arquitetura/arquitetura-geral.md) · [Atlas de diagramas](docs/diagrams/README.md) · [APIs e dados](docs/referencia/catalogo-de-apis.md)
- [Segurança pós-quântica](docs/seguranca/criptografia-pos-quantica.md) · [Concorrência e escalabilidade](docs/escalabilidade/README.md) · [Dashboards Grafana](docs/observabilidade/dashboards/README.md)
- [Manual operacional](docs/operacao/manual-operacional.md) · [Matriz de validação](docs/qualidade/matriz-de-validacao.md) · [Inventário integral](docs/referencia/inventario-de-arquivos.md)

## Estrutura completa do repositório

<!-- CJ-INVENTORY:BEGIN -->

**596 arquivos versionados · 101 diretórios**

Árvore integral gerada a partir dos arquivos rastreados pelo Git. Expanda as áreas para navegar.

<details>
<summary><strong>.github/</strong></summary>

- [.github/](.github/)
  - [workflows/](.github/workflows/)
    - [ci.yml](.github/workflows/ci.yml)
  - [CI.md](.github/CI.md)
  - [dependabot.yml](.github/dependabot.yml)

</details>

<details>
<summary><strong>apps/</strong></summary>

- [apps/](apps/)
  - [autoscaler/](apps/autoscaler/)
    - [Dockerfile](apps/autoscaler/Dockerfile)
    - [README.md](apps/autoscaler/README.md)
    - [index.js](apps/autoscaler/index.js)
    - [package-lock.json](apps/autoscaler/package-lock.json)
    - [package.json](apps/autoscaler/package.json)
  - [backend/](apps/backend/)
    - [accounts-api/](apps/backend/accounts-api/)
      - [accounts_api/](apps/backend/accounts-api/accounts_api/)
        - [__init__.py](apps/backend/accounts-api/accounts_api/__init__.py)
        - [__main__.py](apps/backend/accounts-api/accounts_api/__main__.py)
        - [admin.py](apps/backend/accounts-api/accounts_api/admin.py)
        - [banking_extras.py](apps/backend/accounts-api/accounts_api/banking_extras.py)
        - [cards.py](apps/backend/accounts-api/accounts_api/cards.py)
        - [domain.py](apps/backend/accounts-api/accounts_api/domain.py)
        - [main.py](apps/backend/accounts-api/accounts_api/main.py)
        - [metrics.py](apps/backend/accounts-api/accounts_api/metrics.py)
        - [models.py](apps/backend/accounts-api/accounts_api/models.py)
        - [params.py](apps/backend/accounts-api/accounts_api/params.py)
        - [payloads.py](apps/backend/accounts-api/accounts_api/payloads.py)
        - [pix.py](apps/backend/accounts-api/accounts_api/pix.py)
        - [ports.py](apps/backend/accounts-api/accounts_api/ports.py)
        - [pqc.py](apps/backend/accounts-api/accounts_api/pqc.py)
        - [presenters.py](apps/backend/accounts-api/accounts_api/presenters.py)
        - [repositories.py](apps/backend/accounts-api/accounts_api/repositories.py)
        - [routes.py](apps/backend/accounts-api/accounts_api/routes.py)
        - [services.py](apps/backend/accounts-api/accounts_api/services.py)
        - [settings.py](apps/backend/accounts-api/accounts_api/settings.py)
      - [tests/](apps/backend/accounts-api/tests/)
        - [integration/](apps/backend/accounts-api/tests/integration/)
          - [__init__.py](apps/backend/accounts-api/tests/integration/__init__.py)
          - [conftest.py](apps/backend/accounts-api/tests/integration/conftest.py)
          - [test_accounts.py](apps/backend/accounts-api/tests/integration/test_accounts.py)
          - [test_hardening.py](apps/backend/accounts-api/tests/integration/test_hardening.py)
          - [test_pqc_api.py](apps/backend/accounts-api/tests/integration/test_pqc_api.py)
        - [unit/](apps/backend/accounts-api/tests/unit/)
          - [golden/](apps/backend/accounts-api/tests/unit/golden/)
            - [README.md](apps/backend/accounts-api/tests/unit/golden/README.md)
            - [accounts_golden.json](apps/backend/accounts-api/tests/unit/golden/accounts_golden.json)
          - [__init__.py](apps/backend/accounts-api/tests/unit/__init__.py)
          - [fakes.py](apps/backend/accounts-api/tests/unit/fakes.py)
          - [test_admin.py](apps/backend/accounts-api/tests/unit/test_admin.py)
          - [test_banking_extras.py](apps/backend/accounts-api/tests/unit/test_banking_extras.py)
          - [test_concurrency_control.py](apps/backend/accounts-api/tests/unit/test_concurrency_control.py)
          - [test_domain.py](apps/backend/accounts-api/tests/unit/test_domain.py)
          - [test_golden.py](apps/backend/accounts-api/tests/unit/test_golden.py)
          - [test_payloads_and_presenters.py](apps/backend/accounts-api/tests/unit/test_payloads_and_presenters.py)
          - [test_pix.py](apps/backend/accounts-api/tests/unit/test_pix.py)
          - [test_pqc_receipts.py](apps/backend/accounts-api/tests/unit/test_pqc_receipts.py)
          - [test_scheduled_queue.py](apps/backend/accounts-api/tests/unit/test_scheduled_queue.py)
          - [test_services.py](apps/backend/accounts-api/tests/unit/test_services.py)
          - [test_settings.py](apps/backend/accounts-api/tests/unit/test_settings.py)
          - [test_sql_contract.py](apps/backend/accounts-api/tests/unit/test_sql_contract.py)
        - [__init__.py](apps/backend/accounts-api/tests/__init__.py)
      - [Dockerfile](apps/backend/accounts-api/Dockerfile)
      - [README.md](apps/backend/accounts-api/README.md)
      - [pyproject.toml](apps/backend/accounts-api/pyproject.toml)
      - [requirements-dev.txt](apps/backend/accounts-api/requirements-dev.txt)
      - [requirements.txt](apps/backend/accounts-api/requirements.txt)
    - [auth-service/](apps/backend/auth-service/)
      - [auth_service/](apps/backend/auth-service/auth_service/)
        - [__init__.py](apps/backend/auth-service/auth_service/__init__.py)
        - [__main__.py](apps/backend/auth-service/auth_service/__main__.py)
        - [domain.py](apps/backend/auth-service/auth_service/domain.py)
        - [email_verification.py](apps/backend/auth-service/auth_service/email_verification.py)
        - [errors.py](apps/backend/auth-service/auth_service/errors.py)
        - [google_client.py](apps/backend/auth-service/auth_service/google_client.py)
        - [google_oauth.py](apps/backend/auth-service/auth_service/google_oauth.py)
        - [main.py](apps/backend/auth-service/auth_service/main.py)
        - [metrics.py](apps/backend/auth-service/auth_service/metrics.py)
        - [models.py](apps/backend/auth-service/auth_service/models.py)
        - [passwords.py](apps/backend/auth-service/auth_service/passwords.py)
        - [payloads.py](apps/backend/auth-service/auth_service/payloads.py)
        - [ports.py](apps/backend/auth-service/auth_service/ports.py)
        - [repositories.py](apps/backend/auth-service/auth_service/repositories.py)
        - [routes.py](apps/backend/auth-service/auth_service/routes.py)
        - [services.py](apps/backend/auth-service/auth_service/services.py)
        - [settings.py](apps/backend/auth-service/auth_service/settings.py)
        - [smtp_check.py](apps/backend/auth-service/auth_service/smtp_check.py)
      - [tests/](apps/backend/auth-service/tests/)
        - [integration/](apps/backend/auth-service/tests/integration/)
          - [__init__.py](apps/backend/auth-service/tests/integration/__init__.py)
          - [conftest.py](apps/backend/auth-service/tests/integration/conftest.py)
          - [test_auth.py](apps/backend/auth-service/tests/integration/test_auth.py)
          - [test_contract.py](apps/backend/auth-service/tests/integration/test_contract.py)
          - [test_email_signup.py](apps/backend/auth-service/tests/integration/test_email_signup.py)
          - [test_google_oauth.py](apps/backend/auth-service/tests/integration/test_google_oauth.py)
        - [unit/](apps/backend/auth-service/tests/unit/)
          - [golden/](apps/backend/auth-service/tests/unit/golden/)
            - [auth_golden.json](apps/backend/auth-service/tests/unit/golden/auth_golden.json)
          - [__init__.py](apps/backend/auth-service/tests/unit/__init__.py)
          - [fakes.py](apps/backend/auth-service/tests/unit/fakes.py)
          - [test_cpf.py](apps/backend/auth-service/tests/unit/test_cpf.py)
          - [test_email_verification.py](apps/backend/auth-service/tests/unit/test_email_verification.py)
          - [test_google_oauth.py](apps/backend/auth-service/tests/unit/test_google_oauth.py)
          - [test_passwords.py](apps/backend/auth-service/tests/unit/test_passwords.py)
          - [test_services.py](apps/backend/auth-service/tests/unit/test_services.py)
          - [test_settings.py](apps/backend/auth-service/tests/unit/test_settings.py)
        - [__init__.py](apps/backend/auth-service/tests/__init__.py)
      - [Dockerfile](apps/backend/auth-service/Dockerfile)
      - [README.md](apps/backend/auth-service/README.md)
      - [pyproject.toml](apps/backend/auth-service/pyproject.toml)
      - [requirements-dev.txt](apps/backend/auth-service/requirements-dev.txt)
      - [requirements.txt](apps/backend/auth-service/requirements.txt)
    - [common/](apps/backend/common/)
      - [aurora_common/](apps/backend/common/aurora_common/)
        - [__init__.py](apps/backend/common/aurora_common/__init__.py)
        - [asgi.py](apps/backend/common/aurora_common/asgi.py)
        - [auth.py](apps/backend/common/aurora_common/auth.py)
        - [db.py](apps/backend/common/aurora_common/db.py)
        - [dbcheck.py](apps/backend/common/aurora_common/dbcheck.py)
        - [durations.py](apps/backend/common/aurora_common/durations.py)
        - [errors.py](apps/backend/common/aurora_common/errors.py)
        - [jsonlog.py](apps/backend/common/aurora_common/jsonlog.py)
        - [metrics.py](apps/backend/common/aurora_common/metrics.py)
        - [netutil.py](apps/backend/common/aurora_common/netutil.py)
        - [runtime.py](apps/backend/common/aurora_common/runtime.py)
        - [security.py](apps/backend/common/aurora_common/security.py)
        - [settings.py](apps/backend/common/aurora_common/settings.py)
        - [timefmt.py](apps/backend/common/aurora_common/timefmt.py)
        - [validation.py](apps/backend/common/aurora_common/validation.py)
        - [web.py](apps/backend/common/aurora_common/web.py)
      - [aurora_testing/](apps/backend/common/aurora_testing/)
        - [__init__.py](apps/backend/common/aurora_testing/__init__.py)
        - [data.py](apps/backend/common/aurora_testing/data.py)
        - [metrics.py](apps/backend/common/aurora_testing/metrics.py)
        - [tokens.py](apps/backend/common/aurora_testing/tokens.py)
      - [tests/](apps/backend/common/tests/)
        - [__init__.py](apps/backend/common/tests/__init__.py)
        - [test_asgi.py](apps/backend/common/tests/test_asgi.py)
        - [test_dbcheck.py](apps/backend/common/tests/test_dbcheck.py)
        - [test_jsonlog.py](apps/backend/common/tests/test_jsonlog.py)
        - [test_packaging.py](apps/backend/common/tests/test_packaging.py)
        - [test_security.py](apps/backend/common/tests/test_security.py)
        - [test_settings_loader.py](apps/backend/common/tests/test_settings_loader.py)
        - [test_testing_helpers.py](apps/backend/common/tests/test_testing_helpers.py)
        - [test_utils.py](apps/backend/common/tests/test_utils.py)
      - [README.md](apps/backend/common/README.md)
    - [payments-service/](apps/backend/payments-service/)
      - [payments_service/](apps/backend/payments-service/payments_service/)
        - [__init__.py](apps/backend/payments-service/payments_service/__init__.py)
        - [__main__.py](apps/backend/payments-service/payments_service/__main__.py)
        - [accounts_client.py](apps/backend/payments-service/payments_service/accounts_client.py)
        - [main.py](apps/backend/payments-service/payments_service/main.py)
        - [metrics.py](apps/backend/payments-service/payments_service/metrics.py)
        - [payloads.py](apps/backend/payments-service/payments_service/payloads.py)
        - [ports.py](apps/backend/payments-service/payments_service/ports.py)
        - [routes.py](apps/backend/payments-service/payments_service/routes.py)
        - [services.py](apps/backend/payments-service/payments_service/services.py)
        - [settings.py](apps/backend/payments-service/payments_service/settings.py)
      - [tests/](apps/backend/payments-service/tests/)
        - [integration/](apps/backend/payments-service/tests/integration/)
          - [__init__.py](apps/backend/payments-service/tests/integration/__init__.py)
          - [test_payments_http.py](apps/backend/payments-service/tests/integration/test_payments_http.py)
        - [unit/](apps/backend/payments-service/tests/unit/)
          - [__init__.py](apps/backend/payments-service/tests/unit/__init__.py)
          - [test_payments.py](apps/backend/payments-service/tests/unit/test_payments.py)
          - [test_settings.py](apps/backend/payments-service/tests/unit/test_settings.py)
        - [__init__.py](apps/backend/payments-service/tests/__init__.py)
      - [Dockerfile](apps/backend/payments-service/Dockerfile)
      - [README.md](apps/backend/payments-service/README.md)
      - [pyproject.toml](apps/backend/payments-service/pyproject.toml)
      - [requirements-dev.txt](apps/backend/payments-service/requirements-dev.txt)
      - [requirements.txt](apps/backend/payments-service/requirements.txt)
    - [.dockerignore](apps/backend/.dockerignore)
    - [Dockerfile.test](apps/backend/Dockerfile.test)
    - [README.md](apps/backend/README.md)
    - [pyproject.toml](apps/backend/pyproject.toml)
    - [requirements-test.txt](apps/backend/requirements-test.txt)
    - [run-tests.sh](apps/backend/run-tests.sh)
  - [firewall/](apps/firewall/)
    - [README.md](apps/firewall/README.md)
    - [nginx.conf](apps/firewall/nginx.conf)
  - [frontend/](apps/frontend/)
    - [public/](apps/frontend/public/)
      - [assets/](apps/frontend/public/assets/)
        - [css/](apps/frontend/public/assets/css/)
          - [admin.css](apps/frontend/public/assets/css/admin.css)
          - [cadastro.css](apps/frontend/public/assets/css/cadastro.css)
          - [conta.css](apps/frontend/public/assets/css/conta.css)
          - [dashboard.css](apps/frontend/public/assets/css/dashboard.css)
          - [login.css](apps/frontend/public/assets/css/login.css)
          - [motion.css](apps/frontend/public/assets/css/motion.css)
          - [pagamentos.css](apps/frontend/public/assets/css/pagamentos.css)
          - [perfil.css](apps/frontend/public/assets/css/perfil.css)
          - [pix.css](apps/frontend/public/assets/css/pix.css)
          - [transferencias.css](apps/frontend/public/assets/css/transferencias.css)
        - [images/](apps/frontend/public/assets/images/)
          - [logo.png](apps/frontend/public/assets/images/logo.png)
        - [js/](apps/frontend/public/assets/js/)
          - [admin.js](apps/frontend/public/assets/js/admin.js)
          - [cadastro.js](apps/frontend/public/assets/js/cadastro.js)
          - [conta.js](apps/frontend/public/assets/js/conta.js)
          - [dashboard.js](apps/frontend/public/assets/js/dashboard.js)
          - [login.js](apps/frontend/public/assets/js/login.js)
          - [motion.js](apps/frontend/public/assets/js/motion.js)
          - [pagamentos.js](apps/frontend/public/assets/js/pagamentos.js)
          - [perfil.js](apps/frontend/public/assets/js/perfil.js)
          - [pix.js](apps/frontend/public/assets/js/pix.js)
          - [transferencias.js](apps/frontend/public/assets/js/transferencias.js)
      - [admin.html](apps/frontend/public/admin.html)
      - [app.html](apps/frontend/public/app.html)
      - [app.js](apps/frontend/public/app.js)
      - [cadastro.html](apps/frontend/public/cadastro.html)
      - [conta.html](apps/frontend/public/conta.html)
      - [dashboard.html](apps/frontend/public/dashboard.html)
      - [index.html](apps/frontend/public/index.html)
      - [login.html](apps/frontend/public/login.html)
      - [pagamentos.html](apps/frontend/public/pagamentos.html)
      - [perfil.html](apps/frontend/public/perfil.html)
      - [pix.html](apps/frontend/public/pix.html)
      - [styles.css](apps/frontend/public/styles.css)
      - [transferencias.html](apps/frontend/public/transferencias.html)
    - [Dockerfile](apps/frontend/Dockerfile)
    - [PAGINAS_E_CONTRATOS.md](apps/frontend/PAGINAS_E_CONTRATOS.md)
    - [README.md](apps/frontend/README.md)
    - [package-lock.json](apps/frontend/package-lock.json)
    - [package.json](apps/frontend/package.json)
    - [server.js](apps/frontend/server.js)
  - [gateway/](apps/gateway/)
    - [README.md](apps/gateway/README.md)
    - [nginx.conf](apps/gateway/nginx.conf)
  - [lan-dns/](apps/lan-dns/)
    - [Corefile](apps/lan-dns/Corefile)
    - [Dockerfile](apps/lan-dns/Dockerfile)
  - [load-generator/](apps/load-generator/)
    - [Dockerfile](apps/load-generator/Dockerfile)
    - [README.md](apps/load-generator/README.md)
    - [index.js](apps/load-generator/index.js)
    - [package-lock.json](apps/load-generator/package-lock.json)
    - [package.json](apps/load-generator/package.json)
  - [mobile/](apps/mobile/)
    - [assets/](apps/mobile/assets/)
      - [cj-bank-banner.base64.json](apps/mobile/assets/cj-bank-banner.base64.json)
    - [plugins/](apps/mobile/plugins/)
      - [withCjNetworkSecurity.js](apps/mobile/plugins/withCjNetworkSecurity.js)
    - [test/](apps/mobile/test/)
      - [banking-logic.test.cjs](apps/mobile/test/banking-logic.test.cjs)
      - [mobile-https-contract.test.cjs](apps/mobile/test/mobile-https-contract.test.cjs)
    - [vendor/](apps/mobile/vendor/)
      - [deepmerge/](apps/mobile/vendor/deepmerge/)
        - [test/](apps/mobile/vendor/deepmerge/test/)
          - [security.test.cjs](apps/mobile/vendor/deepmerge/test/security.test.cjs)
        - [LICENSE.txt](apps/mobile/vendor/deepmerge/LICENSE.txt)
        - [README.md](apps/mobile/vendor/deepmerge/README.md)
        - [index.d.ts](apps/mobile/vendor/deepmerge/index.d.ts)
        - [index.js](apps/mobile/vendor/deepmerge/index.js)
        - [package.json](apps/mobile/vendor/deepmerge/package.json)
    - [.dockerignore](apps/mobile/.dockerignore)
    - [App.js](apps/mobile/App.js)
    - [Dockerfile](apps/mobile/Dockerfile)
    - [README.md](apps/mobile/README.md)
    - [api-endpoint.js](apps/mobile/api-endpoint.js)
    - [app.json](apps/mobile/app.json)
    - [banking-logic.js](apps/mobile/banking-logic.js)
    - [components.js](apps/mobile/components.js)
    - [design-system.js](apps/mobile/design-system.js)
    - [eas.json](apps/mobile/eas.json)
    - [formatting.js](apps/mobile/formatting.js)
    - [nfc-api.js](apps/mobile/nfc-api.js)
    - [nfc-api.web.js](apps/mobile/nfc-api.web.js)
    - [package-lock.json](apps/mobile/package-lock.json)
    - [package.json](apps/mobile/package.json)
    - [session-store.js](apps/mobile/session-store.js)
    - [session-store.web.js](apps/mobile/session-store.web.js)
    - [start-expo.sh](apps/mobile/start-expo.sh)
    - [styles.js](apps/mobile/styles.js)
    - [web-fonts.js](apps/mobile/web-fonts.js)
  - [portal/](apps/portal/)
    - [public/](apps/portal/public/)
      - [app.html](apps/portal/public/app.html)
      - [app.js](apps/portal/public/app.js)
      - [index.html](apps/portal/public/index.html)
      - [styles.css](apps/portal/public/styles.css)
    - [Dockerfile](apps/portal/Dockerfile)
    - [README.md](apps/portal/README.md)
    - [package-lock.json](apps/portal/package-lock.json)
    - [package.json](apps/portal/package.json)
    - [server.js](apps/portal/server.js)
  - [tls-edge/](apps/tls-edge/)
    - [README.md](apps/tls-edge/README.md)
    - [nginx.conf](apps/tls-edge/nginx.conf)
    - [nginx.pqc.conf](apps/tls-edge/nginx.pqc.conf)
  - [README.md](apps/README.md)

</details>

<details>
<summary><strong>assets/</strong></summary>

- [assets/](assets/)
  - [readme/](assets/readme/)
    - [architecture.svg](assets/readme/architecture.svg)
    - [cj-bank-master.svg](assets/readme/cj-bank-master.svg)
    - [delivery-flow.svg](assets/readme/delivery-flow.svg)
    - [engineering.svg](assets/readme/engineering.svg)
    - [scaling-flow.svg](assets/readme/scaling-flow.svg)
    - [security-flow.svg](assets/readme/security-flow.svg)
    - [signal-static.svg](assets/readme/signal-static.svg)
    - [signal.gif](assets/readme/signal.gif)
    - [telemetry-flow.svg](assets/readme/telemetry-flow.svg)
    - [transaction-flow.svg](assets/readme/transaction-flow.svg)
  - [README.md](assets/README.md)
  - [cj-bank-banner.jpg](assets/cj-bank-banner.jpg)

</details>

<details>
<summary><strong>db/</strong></summary>

- [db/](db/)
  - [mariadb/](db/mariadb/)
    - [001_schema.sql](db/mariadb/001_schema.sql)
    - [002_app_role.sh](db/mariadb/002_app_role.sh)
    - [003_zabbix_monitor.sh](db/mariadb/003_zabbix_monitor.sh)
    - [004_staff_admin.sql](db/mariadb/004_staff_admin.sql)
    - [005_email_signup.sql](db/mariadb/005_email_signup.sql)
    - [006_performance_indexes.sql](db/mariadb/006_performance_indexes.sql)
    - [README.md](db/mariadb/README.md)
  - [Dockerfile](db/Dockerfile)
  - [README.md](db/README.md)
  - [healthcheck.sh](db/healthcheck.sh)

</details>

<details>
<summary><strong>docs/</strong></summary>

- [docs/](docs/)
  - [aplicacao/](docs/aplicacao/)
    - [README.md](docs/aplicacao/README.md)
    - [accounts-api.md](docs/aplicacao/accounts-api.md)
    - [agendamentos.md](docs/aplicacao/agendamentos.md)
    - [autenticacao.md](docs/aplicacao/autenticacao.md)
    - [auth-service.md](docs/aplicacao/auth-service.md)
    - [backend.md](docs/aplicacao/backend.md)
    - [biblioteca-compartilhada.md](docs/aplicacao/biblioteca-compartilhada.md)
    - [cartoes.md](docs/aplicacao/cartoes.md)
    - [console-gerencial.md](docs/aplicacao/console-gerencial.md)
    - [contratos-de-servicos.md](docs/aplicacao/contratos-de-servicos.md)
    - [frontend-web.md](docs/aplicacao/frontend-web.md)
    - [mobile.md](docs/aplicacao/mobile.md)
    - [payments-service.md](docs/aplicacao/payments-service.md)
    - [pix.md](docs/aplicacao/pix.md)
  - [arquitetura/](docs/arquitetura/)
    - [README.md](docs/arquitetura/README.md)
    - [arquitetura-geral.md](docs/arquitetura/arquitetura-geral.md)
    - [dependencias.md](docs/arquitetura/dependencias.md)
    - [fluxo-de-requisicoes.md](docs/arquitetura/fluxo-de-requisicoes.md)
    - [kubernetes.md](docs/arquitetura/kubernetes.md)
    - [microsservicos.md](docs/arquitetura/microsservicos.md)
    - [redes-e-portas.md](docs/arquitetura/redes-e-portas.md)
  - [dados/](docs/dados/)
    - [README.md](docs/dados/README.md)
    - [dicionario-de-dados.md](docs/dados/dicionario-de-dados.md)
    - [indices-e-migracoes.md](docs/dados/indices-e-migracoes.md)
    - [integridade-transacional.md](docs/dados/integridade-transacional.md)
    - [mariadb.md](docs/dados/mariadb.md)
    - [modelo-entidade-relacionamento.md](docs/dados/modelo-entidade-relacionamento.md)
    - [persistencia.md](docs/dados/persistencia.md)
    - [postgresql-zabbix.md](docs/dados/postgresql-zabbix.md)
  - [diagrams/](docs/diagrams/)
    - [CJ-Bank-Arquitetura-Atual.drawio](docs/diagrams/CJ-Bank-Arquitetura-Atual.drawio)
    - [CJ-Bank-Arquitetura-Atual.svg](docs/diagrams/CJ-Bank-Arquitetura-Atual.svg)
    - [CJ-Bank-Atlas.drawio](docs/diagrams/CJ-Bank-Atlas.drawio)
    - [README.md](docs/diagrams/README.md)
    - [arquitetura-geral.svg](docs/diagrams/arquitetura-geral.svg)
    - [ci-cd.svg](docs/diagrams/ci-cd.svg)
    - [dados.svg](docs/diagrams/dados.svg)
    - [escalabilidade.svg](docs/diagrams/escalabilidade.svg)
    - [identidade.svg](docs/diagrams/identidade.svg)
    - [logs.svg](docs/diagrams/logs.svg)
    - [microsservicos.svg](docs/diagrams/microsservicos.svg)
    - [monitoramento.svg](docs/diagrams/monitoramento.svg)
    - [pqc.svg](docs/diagrams/pqc.svg)
    - [recuperacao.svg](docs/diagrams/recuperacao.svg)
    - [redes.svg](docs/diagrams/redes.svg)
    - [transacoes.svg](docs/diagrams/transacoes.svg)
  - [escalabilidade/](docs/escalabilidade/)
    - [README.md](docs/escalabilidade/README.md)
    - [autoscaling.md](docs/escalabilidade/autoscaling.md)
    - [cache.md](docs/escalabilidade/cache.md)
    - [capacidade-e-desempenho.md](docs/escalabilidade/capacidade-e-desempenho.md)
    - [concorrencia.md](docs/escalabilidade/concorrencia.md)
    - [connection-pooling.md](docs/escalabilidade/connection-pooling.md)
    - [evolucao.md](docs/escalabilidade/evolucao.md)
    - [filas-e-workers.md](docs/escalabilidade/filas-e-workers.md)
    - [load-balancing.md](docs/escalabilidade/load-balancing.md)
    - [otimizacao-sql.md](docs/escalabilidade/otimizacao-sql.md)
    - [paralelismo.md](docs/escalabilidade/paralelismo.md)
  - [historico/](docs/historico/)
    - [auditorias/](docs/historico/auditorias/)
      - [2026-11-16-documentacao.md](docs/historico/auditorias/2026-11-16-documentacao.md)
      - [indice-documental-2026-11-16.md](docs/historico/auditorias/indice-documental-2026-11-16.md)
      - [inventario-2026-11-16.md](docs/historico/auditorias/inventario-2026-11-16.md)
    - [decisoes/](docs/historico/decisoes/)
      - [2026-10-29-arquitetura.md](docs/historico/decisoes/2026-10-29-arquitetura.md)
      - [2026-11-16-criptografia.md](docs/historico/decisoes/2026-11-16-criptografia.md)
    - [incidentes/](docs/historico/incidentes/)
      - [incidente-simulado.md](docs/historico/incidentes/incidente-simulado.md)
    - [migracoes/](docs/historico/migracoes/)
      - [backend-python.md](docs/historico/migracoes/backend-python.md)
    - [validacoes/](docs/historico/validacoes/)
      - [2026-10-29.md](docs/historico/validacoes/2026-10-29.md)
      - [instalacao-e-testes.md](docs/historico/validacoes/instalacao-e-testes.md)
      - [readme-2026-11-17.md](docs/historico/validacoes/readme-2026-11-17.md)
    - [README.md](docs/historico/README.md)
    - [changelog.md](docs/historico/changelog.md)
    - [decisoes-arquiteturais.md](docs/historico/decisoes-arquiteturais.md)
  - [instalacao/](docs/instalacao/)
    - [README.md](docs/instalacao/README.md)
    - [configuracao-env.md](docs/instalacao/configuracao-env.md)
    - [https-local.md](docs/instalacao/https-local.md)
    - [instalacao-completa.md](docs/instalacao/instalacao-completa.md)
    - [lan-https.md](docs/instalacao/lan-https.md)
    - [mobile.md](docs/instalacao/mobile.md)
    - [modos-de-deploy.md](docs/instalacao/modos-de-deploy.md)
    - [novo-computador.md](docs/instalacao/novo-computador.md)
    - [publicacao-web.md](docs/instalacao/publicacao-web.md)
    - [requisitos.md](docs/instalacao/requisitos.md)
    - [smtp-e-google-oauth.md](docs/instalacao/smtp-e-google-oauth.md)
    - [smtp-e-verificacao-email.md](docs/instalacao/smtp-e-verificacao-email.md)
  - [observabilidade/](docs/observabilidade/)
    - [dashboards/](docs/observabilidade/dashboards/)
      - [README.md](docs/observabilidade/dashboards/README.md)
      - [capacidade.md](docs/observabilidade/dashboards/capacidade.md)
      - [disponibilidade.md](docs/observabilidade/dashboards/disponibilidade.md)
      - [seguranca-pos-quantica.md](docs/observabilidade/dashboards/seguranca-pos-quantica.md)
      - [transacoes.md](docs/observabilidade/dashboards/transacoes.md)
      - [visao-geral.md](docs/observabilidade/dashboards/visao-geral.md)
    - [README.md](docs/observabilidade/README.md)
    - [alertmanager.md](docs/observabilidade/alertmanager.md)
    - [alloy.md](docs/observabilidade/alloy.md)
    - [arquitetura.md](docs/observabilidade/arquitetura.md)
    - [catalogo-de-alertas.md](docs/observabilidade/catalogo-de-alertas.md)
    - [catalogo-de-metricas.md](docs/observabilidade/catalogo-de-metricas.md)
    - [catalogo-de-telemetria.md](docs/observabilidade/catalogo-de-telemetria.md)
    - [exporters.md](docs/observabilidade/exporters.md)
    - [grafana.md](docs/observabilidade/grafana.md)
    - [loki.md](docs/observabilidade/loki.md)
    - [manual.md](docs/observabilidade/manual.md)
    - [mitre-attack.md](docs/observabilidade/mitre-attack.md)
    - [prometheus.md](docs/observabilidade/prometheus.md)
    - [zabbix.md](docs/observabilidade/zabbix.md)
  - [operacao/](docs/operacao/)
    - [README.md](docs/operacao/README.md)
    - [atualizacao.md](docs/operacao/atualizacao.md)
    - [automacoes.md](docs/operacao/automacoes.md)
    - [inicializacao.md](docs/operacao/inicializacao.md)
    - [manual-operacional.md](docs/operacao/manual-operacional.md)
    - [manutencao.md](docs/operacao/manutencao.md)
    - [troubleshooting.md](docs/operacao/troubleshooting.md)
  - [playbooks/](docs/playbooks/)
    - [ALERTA_PROMETHEUS.md](docs/playbooks/ALERTA_PROMETHEUS.md)
    - [AUTENTICACAO_FALHANDO.md](docs/playbooks/AUTENTICACAO_FALHANDO.md)
    - [FRONTEND_HTTP500.md](docs/playbooks/FRONTEND_HTTP500.md)
    - [GRAFANA_SEM_DADOS.md](docs/playbooks/GRAFANA_SEM_DADOS.md)
    - [INCIDENTE_SEGURANCA.md](docs/playbooks/INCIDENTE_SEGURANCA.md)
    - [LOGS_INDISPONIVEIS.md](docs/playbooks/LOGS_INDISPONIVEIS.md)
    - [MARIADB_INDISPONIVEL.md](docs/playbooks/MARIADB_INDISPONIVEL.md)
    - [MOBILE_HTTPS_NFC.md](docs/playbooks/MOBILE_HTTPS_NFC.md)
    - [README.md](docs/playbooks/README.md)
    - [RECUPERACAO_DADOS.md](docs/playbooks/RECUPERACAO_DADOS.md)
    - [TRANSACOES_FALHANDO.md](docs/playbooks/TRANSACOES_FALHANDO.md)
    - [WEB_INDISPONIVEL.md](docs/playbooks/WEB_INDISPONIVEL.md)
    - [ZABBIX_BOOTSTRAP.md](docs/playbooks/ZABBIX_BOOTSTRAP.md)
  - [qualidade/](docs/qualidade/)
    - [README.md](docs/qualidade/README.md)
    - [ci-cd.md](docs/qualidade/ci-cd.md)
    - [matriz-de-validacao.md](docs/qualidade/matriz-de-validacao.md)
    - [testes-desempenho.md](docs/qualidade/testes-desempenho.md)
    - [testes-e2e.md](docs/qualidade/testes-e2e.md)
    - [testes-integracao.md](docs/qualidade/testes-integracao.md)
    - [testes-seguranca.md](docs/qualidade/testes-seguranca.md)
    - [testes-unitarios.md](docs/qualidade/testes-unitarios.md)
  - [referencia/](docs/referencia/)
    - [README.md](docs/referencia/README.md)
    - [catalogo-de-apis.md](docs/referencia/catalogo-de-apis.md)
    - [catalogo-de-configuracoes.md](docs/referencia/catalogo-de-configuracoes.md)
    - [catalogo-de-modulos.md](docs/referencia/catalogo-de-modulos.md)
    - [inventario-de-arquivos.md](docs/referencia/inventario-de-arquivos.md)
    - [variaveis-de-ambiente.md](docs/referencia/variaveis-de-ambiente.md)
    - [versoes-e-dependencias.md](docs/referencia/versoes-e-dependencias.md)
  - [roadmap/](docs/roadmap/)
    - [AUDITORIA_FUNCIONALIDADES_2026-11-23.md](docs/roadmap/AUDITORIA_FUNCIONALIDADES_2026-11-23.md)
    - [README.md](docs/roadmap/README.md)
    - [alta-disponibilidade.md](docs/roadmap/alta-disponibilidade.md)
    - [evolucao-pos-quantica.md](docs/roadmap/evolucao-pos-quantica.md)
    - [melhorias-planejadas.md](docs/roadmap/melhorias-planejadas.md)
    - [redesign-frontend.md](docs/roadmap/redesign-frontend.md)
  - [runbooks/](docs/runbooks/)
    - [ACESSOS_E_SEGREDOS.md](docs/runbooks/ACESSOS_E_SEGREDOS.md)
    - [BACKUP_RESTAURACAO.md](docs/runbooks/BACKUP_RESTAURACAO.md)
    - [DEPLOY_ATUALIZACAO.md](docs/runbooks/DEPLOY_ATUALIZACAO.md)
    - [MANUTENCAO_VERSOES.md](docs/runbooks/MANUTENCAO_VERSOES.md)
    - [MOBILE_NFC.md](docs/runbooks/MOBILE_NFC.md)
    - [OBSERVABILIDADE.md](docs/runbooks/OBSERVABILIDADE.md)
    - [OPERACAO_DIARIA.md](docs/runbooks/OPERACAO_DIARIA.md)
    - [README.md](docs/runbooks/README.md)
    - [RECONCILIACAO_TRANSACOES.md](docs/runbooks/RECONCILIACAO_TRANSACOES.md)
    - [REDE_HTTPS.md](docs/runbooks/REDE_HTTPS.md)
    - [VALIDACAO_PONTA_A_PONTA.md](docs/runbooks/VALIDACAO_PONTA_A_PONTA.md)
    - [VALIDACAO_TESTES.md](docs/runbooks/VALIDACAO_TESTES.md)
    - [ZABBIX_PROVISIONAMENTO.md](docs/runbooks/ZABBIX_PROVISIONAMENTO.md)
  - [seguranca/](docs/seguranca/)
    - [README.md](docs/seguranca/README.md)
    - [autenticacao-e-autorizacao.md](docs/seguranca/autenticacao-e-autorizacao.md)
    - [criptografia-pos-quantica.md](docs/seguranca/criptografia-pos-quantica.md)
    - [criptografia.md](docs/seguranca/criptografia.md)
    - [firewall.md](docs/seguranca/firewall.md)
    - [gerenciamento-de-segredos.md](docs/seguranca/gerenciamento-de-segredos.md)
    - [hardening.md](docs/seguranca/hardening.md)
    - [jwt.md](docs/seguranca/jwt.md)
    - [mfa.md](docs/seguranca/mfa.md)
    - [modelo-de-ameacas.md](docs/seguranca/modelo-de-ameacas.md)
    - [riscos-residuais.md](docs/seguranca/riscos-residuais.md)
    - [tls-e-certificados.md](docs/seguranca/tls-e-certificados.md)
  - [wiki/](docs/wiki/)
    - [Home.md.in](docs/wiki/Home.md.in)
    - [README.md](docs/wiki/README.md)
  - [ALLOY_DOCKER_FILES.md](docs/ALLOY_DOCKER_FILES.md)
  - [API_FLUXOS_DADOS_MAIN.md](docs/API_FLUXOS_DADOS_MAIN.md)
  - [ARCHITECTURE_CURRENT.md](docs/ARCHITECTURE_CURRENT.md)
  - [AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16.md](docs/AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16.md)
  - [CATALOGO_MODULOS_APLICACAO_MAIN.md](docs/CATALOGO_MODULOS_APLICACAO_MAIN.md)
  - [CI_TESTES_OPERACAO_MAIN.md](docs/CI_TESTES_OPERACAO_MAIN.md)
  - [CONCORRENCIA_ESCALABILIDADE.md](docs/CONCORRENCIA_ESCALABILIDADE.md)
  - [CRIPTOGRAFIA_ATUAL_E_PQC.md](docs/CRIPTOGRAFIA_ATUAL_E_PQC.md)
  - [DEPLOYMENT_MODES.md](docs/DEPLOYMENT_MODES.md)
  - [EMAIL_VERIFICATION_SMTP.md](docs/EMAIL_VERIFICATION_SMTP.md)
  - [ESCALABILIDADE_FASE2.md](docs/ESCALABILIDADE_FASE2.md)
  - [FRONTEND_REDESIGN_REFERENCES.md](docs/FRONTEND_REDESIGN_REFERENCES.md)
  - [HTTPS_LOCAL_CJBANK.md](docs/HTTPS_LOCAL_CJBANK.md)
  - [INSTALLATION_AND_TEST_HISTORY.md](docs/INSTALLATION_AND_TEST_HISTORY.md)
  - [INSTALL_HTTPS_NEW_PC.md](docs/INSTALL_HTTPS_NEW_PC.md)
  - [INVENTARIO_ARQUIVOS_MAIN.md](docs/INVENTARIO_ARQUIVOS_MAIN.md)
  - [MANAGER_CONSOLE.md](docs/MANAGER_CONSOLE.md)
  - [MAPA_COMPONENTES_CONFIGURACOES_MAIN.md](docs/MAPA_COMPONENTES_CONFIGURACOES_MAIN.md)
  - [MOBILE_HTTPS_CA.md](docs/MOBILE_HTTPS_CA.md)
  - [OBSERVABILIDADE_DETALHADA_MAIN.md](docs/OBSERVABILIDADE_DETALHADA_MAIN.md)
  - [OBSERVABILITY_CURRENT.md](docs/OBSERVABILITY_CURRENT.md)
  - [OPERATIONS_RUNBOOK.md](docs/OPERATIONS_RUNBOOK.md)
  - [PQC_IMPLEMENTACAO.md](docs/PQC_IMPLEMENTACAO.md)
  - [PROJECT_DECISIONS_HISTORY.md](docs/PROJECT_DECISIONS_HISTORY.md)
  - [README.md](docs/README.md)
  - [SECURITY_BOUNDARIES.md](docs/SECURITY_BOUNDARIES.md)
  - [SERVICES_AND_CONTRACTS.md](docs/SERVICES_AND_CONTRACTS.md)
  - [TRANSACOES_IDENTIDADE_INTEGRIDADE.md](docs/TRANSACOES_IDENTIDADE_INTEGRIDADE.md)
  - [VALIDATION_MATRIX.md](docs/VALIDATION_MATRIX.md)
  - [VERSOES_DEPENDENCIAS_MAIN.md](docs/VERSOES_DEPENDENCIAS_MAIN.md)
  - [architecture.md](docs/architecture.md)
  - [backend-python-migration.md](docs/backend-python-migration.md)
  - [incidente-simulado.md](docs/incidente-simulado.md)
  - [kubernetes-migration.md](docs/kubernetes-migration.md)
  - [pix-api.md](docs/pix-api.md)
  - [validation-2026-10-29.md](docs/validation-2026-10-29.md)

</details>

<details>
<summary><strong>evidence/</strong></summary>

- [evidence/](evidence/)
  - [.gitkeep](evidence/.gitkeep)
  - [README.md](evidence/README.md)

</details>

<details>
<summary><strong>infra/</strong></summary>

- [infra/](infra/)
  - [.env.example](infra/.env.example)
  - [README.md](infra/README.md)
  - [docker-compose.https.yml](infra/docker-compose.https.yml)
  - [docker-compose.lan.yml](infra/docker-compose.lan.yml)
  - [docker-compose.pqc.yml](infra/docker-compose.pqc.yml)
  - [docker-compose.public.yml](infra/docker-compose.public.yml)
  - [docker-compose.security.yml](infra/docker-compose.security.yml)
  - [docker-compose.test.yml](infra/docker-compose.test.yml)
  - [docker-compose.wan.yml](infra/docker-compose.wan.yml)
  - [docker-compose.yml](infra/docker-compose.yml)

</details>

<details>
<summary><strong>k8s/</strong></summary>

- [k8s/](k8s/)
  - [00-namespace.yaml](k8s/00-namespace.yaml)
  - [01-secrets.example.yaml](k8s/01-secrets.example.yaml)
  - [02-configmap.yaml](k8s/02-configmap.yaml)
  - [03-mariadb.yaml](k8s/03-mariadb.yaml)
  - [04-backend-services.yaml](k8s/04-backend-services.yaml)
  - [05-frontend.yaml](k8s/05-frontend.yaml)
  - [06-ingress.yaml](k8s/06-ingress.yaml)
  - [07-pix-ingress.yaml](k8s/07-pix-ingress.yaml)
  - [README.md](k8s/README.md)

</details>

<details>
<summary><strong>logging/</strong></summary>

- [logging/](logging/)
  - [alloy/](logging/alloy/)
    - [README.md](logging/alloy/README.md)
    - [config.alloy](logging/alloy/config.alloy)
  - [loki/](logging/loki/)
    - [README.md](logging/loki/README.md)
    - [loki-config.yml](logging/loki/loki-config.yml)
  - [README.md](logging/README.md)

</details>

<details>
<summary><strong>monitoring/</strong></summary>

- [monitoring/](monitoring/)
  - [alertmanager/](monitoring/alertmanager/)
    - [README.md](monitoring/alertmanager/README.md)
    - [alertmanager.yml](monitoring/alertmanager/alertmanager.yml)
    - [alertmanager.yml.bak](monitoring/alertmanager/alertmanager.yml.bak)
  - [exporters/](monitoring/exporters/)
    - [README.md](monitoring/exporters/README.md)
  - [grafana/](monitoring/grafana/)
    - [provisioning/](monitoring/grafana/provisioning/)
      - [dashboards/](monitoring/grafana/provisioning/dashboards/)
        - [json/](monitoring/grafana/provisioning/dashboards/json/)
          - [capacity.json](monitoring/grafana/provisioning/dashboards/json/capacity.json)
          - [disponibilidade-servicos.json](monitoring/grafana/provisioning/dashboards/json/disponibilidade-servicos.json)
          - [nginx-edge.json](monitoring/grafana/provisioning/dashboards/json/nginx-edge.json)
          - [observability-health.json](monitoring/grafana/provisioning/dashboards/json/observability-health.json)
          - [overview.json](monitoring/grafana/provisioning/dashboards/json/overview.json)
          - [postgres-zabbix.json](monitoring/grafana/provisioning/dashboards/json/postgres-zabbix.json)
          - [pqc-security.json](monitoring/grafana/provisioning/dashboards/json/pqc-security.json)
          - [tls-blackbox.json](monitoring/grafana/provisioning/dashboards/json/tls-blackbox.json)
          - [transacoes-bancarias.json](monitoring/grafana/provisioning/dashboards/json/transacoes-bancarias.json)
        - [dashboards.yml](monitoring/grafana/provisioning/dashboards/dashboards.yml)
      - [datasources/](monitoring/grafana/provisioning/datasources/)
        - [datasources.yml](monitoring/grafana/provisioning/datasources/datasources.yml)
      - [plugins/](monitoring/grafana/provisioning/plugins/)
        - [zabbix.yml](monitoring/grafana/provisioning/plugins/zabbix.yml)
    - [README.md](monitoring/grafana/README.md)
  - [mitre/](monitoring/mitre/)
    - [data/](monitoring/mitre/data/)
      - [enterprise-attack-19.2.json](monitoring/mitre/data/enterprise-attack-19.2.json)
      - [version.txt](monitoring/mitre/data/version.txt)
    - [output/](monitoring/mitre/output/)
      - [events.jsonl](monitoring/mitre/output/events.jsonl)
      - [techniques-platform-filtered.json](monitoring/mitre/output/techniques-platform-filtered.json)
      - [techniques-with-detection-strategy.json](monitoring/mitre/output/techniques-with-detection-strategy.json)
      - [techniques-without-detection-strategy.json](monitoring/mitre/output/techniques-without-detection-strategy.json)
    - [receiver/](monitoring/mitre/receiver/)
      - [Dockerfile](monitoring/mitre/receiver/Dockerfile)
      - [app.py](monitoring/mitre/receiver/app.py)
      - [requirements.txt](monitoring/mitre/receiver/requirements.txt)
    - [scripts/](monitoring/mitre/scripts/)
      - [process_attack.py](monitoring/mitre/scripts/process_attack.py)
    - [README.md](monitoring/mitre/README.md)
    - [alert-technique-mapping.yml](monitoring/mitre/alert-technique-mapping.yml)
    - [compose.mitre.yml](monitoring/mitre/compose.mitre.yml)
    - [compose.mitre.yml.bak](monitoring/mitre/compose.mitre.yml.bak)
    - [inventory.yml](monitoring/mitre/inventory.yml)
  - [prometheus/](monitoring/prometheus/)
    - [Dockerfile](monitoring/prometheus/Dockerfile)
    - [README.md](monitoring/prometheus/README.md)
    - [alert-rules.yml](monitoring/prometheus/alert-rules.yml)
    - [blackbox.yml](monitoring/prometheus/blackbox.yml)
    - [prometheus.yml](monitoring/prometheus/prometheus.yml)
  - [zabbix/](monitoring/zabbix/)
    - [templates/](monitoring/zabbix/templates/)
      - [template_db_mysql_agent2.yaml](monitoring/zabbix/templates/template_db_mysql_agent2.yaml)
      - [template_db_postgresql_agent2.yaml](monitoring/zabbix/templates/template_db_postgresql_agent2.yaml)
    - [tests/](monitoring/zabbix/tests/)
      - [test_bootstrap.py](monitoring/zabbix/tests/test_bootstrap.py)
    - [README.md](monitoring/zabbix/README.md)
    - [bootstrap.py](monitoring/zabbix/bootstrap.py)
    - [postgres-monitor-init.sh](monitoring/zabbix/postgres-monitor-init.sh)
  - [README.md](monitoring/README.md)

</details>

<details>
<summary><strong>public-showcase/</strong></summary>

- [public-showcase/](public-showcase/)
  - [Dockerfile](public-showcase/Dockerfile)
  - [Dockerfile.dockerignore](public-showcase/Dockerfile.dockerignore)
  - [index.html](public-showcase/index.html)

</details>

<details>
<summary><strong>scripts/</strong></summary>

- [scripts/](scripts/)
  - [golden/](scripts/golden/)
    - [generate_golden_vectors.js](scripts/golden/generate_golden_vectors.js)
  - [README.md](scripts/README.md)
  - [admin-grant-role.sh](scripts/admin-grant-role.sh)
  - [admin-revoke-role.sh](scripts/admin-revoke-role.sh)
  - [auditoria-cjbank-total.py](scripts/auditoria-cjbank-total.py)
  - [autoscale-local.py](scripts/autoscale-local.py)
  - [check-docs-links.py](scripts/check-docs-links.py)
  - [check-email-smtp.sh](scripts/check-email-smtp.sh)
  - [check-grafana-dashboards.py](scripts/check-grafana-dashboards.py)
  - [dev-ca.sh](scripts/dev-ca.sh)
  - [generate-doc-inventory.py](scripts/generate-doc-inventory.py)
  - [generate-wiki.py](scripts/generate-wiki.py)
  - [init-pqc.sh](scripts/init-pqc.sh)
  - [lan-web.sh](scripts/lan-web.sh)
  - [migrate-admin.sh](scripts/migrate-admin.sh)
  - [migrate-db.sh](scripts/migrate-db.sh)
  - [migrate-email-signup.sh](scripts/migrate-email-signup.sh)
  - [migrate-performance-indexes.sh](scripts/migrate-performance-indexes.sh)
  - [prepare-lan.py](scripts/prepare-lan.py)
  - [public-web.sh](scripts/public-web.sh)
  - [recover-empty-db.sh](scripts/recover-empty-db.sh)
  - [serve-public-showcase.py](scripts/serve-public-showcase.py)
  - [smoke-test.sh](scripts/smoke-test.sh)
  - [start-cjbank-mobile-wan.sh](scripts/start-cjbank-mobile-wan.sh)
  - [start-cjbank-quick-tunnel.sh](scripts/start-cjbank-quick-tunnel.sh)
  - [stop-cjbank-quick-tunnel.sh](scripts/stop-cjbank-quick-tunnel.sh)
  - [test-admin-console.cjs](scripts/test-admin-console.cjs)
  - [test-autoscale-local.py](scripts/test-autoscale-local.py)
  - [test-cjbank-local.sh](scripts/test-cjbank-local.sh)
  - [test-cjbank-wan.sh](scripts/test-cjbank-wan.sh)
  - [test-firewall.sh](scripts/test-firewall.sh)
  - [test-frontend-integration.cjs](scripts/test-frontend-integration.cjs)
  - [test-frontend-motion.cjs](scripts/test-frontend-motion.cjs)
  - [test-https.sh](scripts/test-https.sh)
  - [test-network.sh](scripts/test-network.sh)
  - [test-pix-pqc-live.py](scripts/test-pix-pqc-live.py)
  - [test-pix-pqc-load.py](scripts/test-pix-pqc-load.py)
  - [test-pqc-tls.sh](scripts/test-pqc-tls.sh)
  - [test-public-compose.py](scripts/test-public-compose.py)
  - [test-system-capacity.py](scripts/test-system-capacity.py)
  - [trust-dev-ca.sh](scripts/trust-dev-ca.sh)
  - [up-cjbank-local.sh](scripts/up-cjbank-local.sh)
  - [up-https.sh](scripts/up-https.sh)
  - [up-pqc.sh](scripts/up-pqc.sh)
  - [validate-cjbank-baseline.sh](scripts/validate-cjbank-baseline.sh)
  - [validate-cjbank-total.sh](scripts/validate-cjbank-total.sh)
  - [validate-e2e.sh](scripts/validate-e2e.sh)
  - [validate-extreme.sh](scripts/validate-extreme.sh)
  - [validate-grafana-provisioning.py](scripts/validate-grafana-provisioning.py)

</details>

<details>
<summary><strong>security/</strong></summary>

- [security/](security/)
  - [README.md](security/README.md)

</details>

- [.gitignore](.gitignore)
- [README.md](README.md)

<!-- CJ-INVENTORY:END -->

[Inventário plano com todos os arquivos](docs/referencia/inventario-de-arquivos.md). Para gerar a árvore após mudanças, adicione os novos caminhos ao índice Git e execute `python3 scripts/generate-doc-inventory.py`.

## Limites e roadmap

O MariaDB é primário único; Redis, HA do banco, mTLS interno, E2EE e KMS/HSM não estão concluídos. PQC é experimental; throughput e negociação híbrida exigem comprovação em runtime. O repositório contém testes e configurações, não certificação de segurança ou garantia de capacidade. Veja [roadmap](docs/roadmap/README.md) e [evidências](evidence/README.md).

### Evoluções planejadas

| Frente | Estado |
| --- | --- |
| Validação do TLS híbrido em ambiente real | Pendente de evidência operacional |
| Capacidade sustentada e concorrência real | Pendente de ensaios controlados |
| Redis para cache compartilhado seguro | Planejado |
| MariaDB com replicação e failover | Planejado |
| mTLS, certificados PQC, rotação e KMS/HSM | Planejado |
| Evolução visual e experiência mobile | Roadmap |

[Roadmap completo](docs/roadmap/README.md) · [Backlog de atualizações e publicação web](docs/roadmap/melhorias-planejadas.md)

## Contribuição

Leia a documentação relevante, preserve os contratos e execute os testes em ambiente isolado. Valide links com `python3 scripts/check-docs-links.py` e o inventário com `python3 scripts/generate-doc-inventory.py --check`. Nunca versionar credenciais ou dados pessoais.

---

<p align="center"><strong>CJ BANK</strong> · Engineering &amp; Cybersecurity Lab</p>
<p align="center"><a href="#cj-bank">Voltar ao topo</a> · <a href="docs/README.md">Documentação técnica</a> · <a href="docs/roadmap/README.md">Roadmap</a></p>
