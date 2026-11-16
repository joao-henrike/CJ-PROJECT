# CJ Bank — Centro de documentação técnica

> **Revisão documental:** 03/11/2026 (índice ampliado) · **Fonte de verdade:** arquivos versionados na `main` do CJ-PROJECT; histórico anterior analisado a partir do commit `c011180d9d60`. A imagem CloudStart enviada como referência orienta somente o **estilo visual**; nenhuma infraestrutura AWS foi inferida. Esta atualização **não** constitui execução de testes ou homologação.

## Primeira execução em outro PC: HTTPS e domínio local

Siga primeiro o [Guia de instalação em outro computador (Debian/Kali, HTTPS e `cjbank.com`)](INSTALL_HTTPS_NEW_PC.md). Ele descreve requisitos, segredos locais, DNS `/etc/hosts`, CA para Firefox, `tls-edge`, configuração do Compose e diagnóstico por erro. **Nesta branch `feat/cj-motion-system-2026-11-13`, não há inicialmente scripts/overlays HTTPS nem firewall com escuta em `8082`:** o guia explica como integrá-los da `origin/main`, preservando `infra/docker-compose.yml` modificado, arquivos `.bak`, frontend e volumes. O domínio é **exclusivamente local**, não público.

## Como navegar

| Documento | O que cobre | Fonte técnica primária |
| --- | --- | --- |
| [Instalação em outro PC com domínio local HTTPS](INSTALL_HTTPS_NEW_PC.md) | Diferenças entre branches, dependências, segredos, TLS, firewall `8082`, validação e troubleshooting | `origin/main`, `scripts/up-cjbank-local.sh`, Docker Compose |
| [Instalação e testes — guia consolidado](INSTALLATION_AND_TEST_HISTORY.md) | Clone, segredos locais, Compose, Grafana, rede, backend, E2E e auditoria extrema | `infra/`, `scripts/`, `monitoring/` |
| [Modernização WEB e MOBILE — 22 referências](FRONTEND_REDESIGN_REFERENCES.md) | 8 sites web originais + 14 apps mobile, fontes oficiais, comparação de UX e plano futuro | `apps/frontend/`, sites indicados |
| [Histórico de decisões e continuidade](PROJECT_DECISIONS_HISTORY.md) | Evidências da integração Grafana e decisões para próximos trabalhos | `main`, GitHub Actions |
| [Arquitetura atual](ARCHITECTURE_CURRENT.md) | Diagramas, serviços, redes, portas, réplicas, modos de operação e limites | `infra/docker-compose.yml`, Nginx |
| [Catálogo de serviços e APIs](SERVICES_AND_CONTRACTS.md) | Responsabilidades, rotas, schema e fluxos do ledger | `apps/backend`, `db/mariadb` |
| [Operações e recuperação](OPERATIONS_RUNBOOK.md) | Inicialização, health checks, backup/restauração segura, diagnóstico | `infra/`, `scripts/` |
| [Segurança e fronteiras de confiança](SECURITY_BOUNDARIES.md) | Segredos, superfícies expostas, proteção e riscos residuais | `security/`, `apps/firewall/` |
| [Observabilidade e alertas](OBSERVABILITY_CURRENT.md) | Prometheus, Grafana, Loki, Alloy, Zabbix e limitações | `monitoring/`, `logging/` |
| [Validação, evidências e lacunas](VALIDATION_MATRIX.md) | O que é automatizado, o que já foi observado, o que ainda não foi provado | `.github/workflows/ci.yml`, `scripts/` |
| [Implantação e Kubernetes](DEPLOYMENT_MODES.md) | Compose atual, perfis opcionais e manifests de referência | `infra/`, `k8s/` |
| [Arquitetura em draw.io](diagrams/README.md) | Desenho editável multipágina, estilo escuro semelhante à referência | Componentes e redes acima |

## Documentação detalhada preexistente — preservada

- [README principal](../README.md): instalação guiada, visão geral e comandos.
- [Arquitetura histórica detalhada](architecture.md): topologia e contratos.
- [Backend Python](../apps/backend/README.md): design e testes do backend.
- [Frontend](../apps/frontend/README.md) e [Mobile](../apps/mobile/README.md).
- [Firewall](../apps/firewall/README.md) e [Autoscaler](../apps/autoscaler/README.md).
- [Segurança](../security/README.md), [Monitoramento](../monitoring/README.md) e [Zabbix](../monitoring/zabbix/README.md).
- [API Pix](pix-api.md), [Migração do backend](backend-python-migration.md), [Incidente simulado](incidente-simulado.md), [Kubernetes](kubernetes-migration.md), [Validação 29/10/2026](validation-2026-10-29.md).

## Regras de interpretação

1. **Declarado no código ≠ comprovado em runtime.** Variáveis, réplicas e testes definidos no repositório não asseguram resultado no host.
2. **Main Compose é a implantação de referência.** `k8s/` é experimental/de migração; `apps/portal/` permanece no repositório, mas não é serviço ativo da stack principal.
3. **Simulação bancária.** O ledger, Pix, cartões, MFA e NFC representam laboratório, sem integração com SPI/DICT, EMV ou dinheiro real.
4. **Sem AWS no CJ-PROJECT.** O exemplo de layout CloudStart não é evidência de ECS, ALB, ECR, RDS ou VPC neste projeto.
5. **Sem declaração de sucesso da CI atual.** Resultados históricos de 29/10/2026 coexistem com falhas de workflow posteriores, descritas em [validação](VALIDATION_MATRIX.md).

## Manutenção

Quando mudar uma interface/porta/rede, atualize primeiro o código/configuração e depois as tabelas de arquitetura, contratos, runbook e os arquivos `.drawio`. Use `docker compose --env-file infra/.env -f infra/docker-compose.yml config` para comparar a configuração resolvida com o desenho; **não** coloque senhas, tokens, dados reais ou dump de banco na documentação.
