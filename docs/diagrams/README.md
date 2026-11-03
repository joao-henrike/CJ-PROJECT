# CJ Bank — Diagramas profissionais de arquitetura

> **Atualizado em 03/11/2026**. Desenhados com base exclusiva nos arquivos existentes no CJ-PROJECT. O exemplo CloudStart foi utilizado somente como referência de **estilo**, sem introduzir recursos AWS.

## Arquivos

- [**Arquitetura CJ Bank — Draw.io editável**](CJ-Bank-Arquitetura-Atual.drawio): arquivo com cinco páginas, todos os painéis, containers, textos, tags e conectores nativos editáveis.
- [**Prévia vetorial SVG — página 1**](CJ-Bank-Arquitetura-Atual.svg): referência rápida da visão geral.

## Páginas do Draw.io

1. **Docker Host e Containers**: seis redes delimitadas, 21 serviços do perfil padrão mais os perfis opcionais mobile/autoscaler, réplicas, portas e fluxos principais. Os vínculos de rede aparecem em cada container, mesmo quando participa de duas redes; a disposição mostra a zona predominante.
2. **Matriz de Redes**: inventário dos 23 serviços Compose × seis bridges, sem inferir vínculos ausentes.
3. **Fluxos Bancários**: autenticação, ledger, Pix, pagamentos, NFC fictício e 12 tabelas transacionais.
4. **Observabilidade**: Prometheus, Alertmanager, Grafana, exporters, Alloy/Loki e stack Zabbix/PostgreSQL.
5. **Operação e Perfis**: bootstrap Compose, portas publicadas, perfis opcionais, CI e Kubernetes de referência (não ativo).

## Cores e convenções

| Cor | Zona |
|---|---|
| Lilás | `edge_net`: firewall e gateways |
| Verde | `client_net`: tráfego sintético |
| Âmbar | `bank_net`: frontend e APIs |
| Turquesa | `observability_net`: métricas e logs |
| Rosa | `data_net`: banco transacional |
| Coral | `zabbix_net`: monitoramento dedicado |

Um container conectado a duas redes **não é duplicado**; a caixa lista suas associações. Portas `127.0.0.1:PORT` correspondem ao host, e `:PORT` às portas internas. Tracejado indica fallback, exceção ou recurso opcional; **não** indica redundância automática.

## Fontes e limites

Fonte principal: [Compose](../../infra/docker-compose.yml); detalhes: [arquitetura](../ARCHITECTURE_CURRENT.md), [operações](../OPERATIONS_RUNBOOK.md), [observabilidade](../OBSERVABILITY_CURRENT.md) e [contratos](../SERVICES_AND_CONTRACTS.md). O desenho mostra a configuração declarada, não um deploy verificado. MariaDB é instância única, standby exige comutação manual e Kubernetes permanece material de referência.

Abra o arquivo via [diagrams.net](https://app.diagrams.net/) > **File > Open From > Device**.
