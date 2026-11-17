<p align="center">
  <img src="cjbank-media/cj-bank-banner.jpg" alt="CJ BANK" width="100%" />
</p>

# CJ BANK | Engineering Knowledge Base

**Arquitetura distribuída · Engenharia de software · Cibersegurança · Observabilidade**

Bem-vindo à base de conhecimento do CJ BANK. Esta Wiki reúne o trabalho de engenharia do projeto em um manual navegável: desde a primeira instalação até a análise da arquitetura, contratos de APIs, segurança, escalabilidade, dados, monitoramento, qualidade e resposta a incidentes.

> **Escopo:** laboratório acadêmico de uma instituição fictícia. Não opera dinheiro real, não integra SPI/DICT e não tem certificação bancária de produção.

<p align="center"><strong>{{PAGES}} páginas de conhecimento · {{SECTIONS}} áreas técnicas · {{FILES}} arquivos rastreados no repositório</strong></p>

## Comece por aqui

| Quero... | Caminho |
| --- | --- |
| Conhecer a arquitetura | [Arquitetura geral]({{WIKI}}/02-Arquitetura-arquitetura-geral) |
| Instalar o sistema | [Instalação completa]({{WIKI}}/01-Instalacao-instalacao-completa) |
| Conhecer as APIs e dados | [Catálogo de APIs]({{WIKI}}/12-Referencia-catalogo-de-apis) |
| Entender a segurança pós-quântica | [PQC experimental]({{WIKI}}/05-Seguranca-criptografia-pos-quantica) |
| Acompanhar capacidade e métricas | [Dashboards Grafana]({{WIKI}}/07-Observabilidade-dashboards) |
| Operar e diagnosticar falhas | [Runbooks]({{WIKI}}/09-Runbooks) · [Playbooks]({{WIKI}}/10-Playbooks) |

## A arquitetura em uma visão

![Arquitetura lógica do CJ BANK](cjbank-media/arquitetura-geral.svg)

A borda TLS, firewall e gateway Nginx encaminham requisições web e mobile às APIs FastAPI. Auth e Accounts usam MariaDB, enquanto Payments delega operações ao ledger. A observabilidade reúne métricas, logs, alertas e monitoramento de banco. O modo híbrido PQC é experimental e opcional.

## Mapa de conhecimento

| Área | Conteúdo |
| --- | --- |
{{NAV_TABLE}}

## Engenharia em foco

| Domínio | O que está versionado | Limite de interpretação |
| --- | --- | --- |
| Backend | FastAPI, modelo transacional, serviços separados, testes | Código e testes não equivalem a operação homologada |
| Performance | Escala horizontal, admissão, pools configuráveis, workers e autoscaler de host | RPS máximo ainda depende de ensaio isolado |
| Segurança | TLS local, MFA e PQC experimental ML-DSA/ML-KEM | Não significa E2EE, mTLS ou certificação |
| Observabilidade | Grafana, Prometheus, Zabbix, Loki/Alloy | Importação de dashboards não comprova coleta |
| Dados | MariaDB como ledger, PostgreSQL dedicado ao Zabbix | Alta disponibilidade do primário ainda é uma evolução |

## Navegação por perfil

- **Desenvolvedor:** [Aplicação]({{WIKI}}/03-Aplicacao) → [Referência técnica]({{WIKI}}/12-Referencia) → [Qualidade]({{WIKI}}/11-Qualidade).
- **DevOps/SRE:** [Instalação]({{WIKI}}/01-Instalacao) → [Escalabilidade]({{WIKI}}/06-Escalabilidade) → [Observabilidade]({{WIKI}}/07-Observabilidade) → [Operação]({{WIKI}}/08-Operacao).
- **Segurança:** [Cibersegurança]({{WIKI}}/05-Seguranca) → [Playbooks]({{WIKI}}/10-Playbooks) → [Histórico]({{WIKI}}/14-Historico).

## Fonte e manutenção

O repositório principal é a fonte de verdade. Esta edição da Wiki foi gerada a partir de um snapshot Git: [commit {{SHORT_SHA}}]({{REPO}}/commit/{{SHA}}).

[Acessar repositório]({{REPO}}) · [Código e documentação]({{REPO}}/tree/{{SHA}}) · [GitHub Actions]({{REPO}}/actions) · [Roadmap]({{WIKI}}/15-Roadmap).

Não inclua credenciais, dados reais ou evidências sensíveis. As páginas marcadas como geradas devem ser atualizadas na documentação de origem, não editadas manualmente.
