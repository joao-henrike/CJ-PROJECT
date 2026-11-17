# Atlas de diagramas — CJ BANK

[Centro de documentação](../README.md) · [Atlas editável de 12 páginas](CJ-Bank-Atlas.drawio)

Diagramas lógicos declarativos, com limitações explícitas; não são evidência de execução. As versões SVG são individuais.

- [Arquitetura geral](arquitetura-geral.svg)
- [Microsserviços](microsservicos.svg)
- [Topologia de rede](redes.svg)
- [Dados e dependências](dados.svg)
- [Criptografia pós-quântica](pqc.svg)
- [Paralelismo e autoscaling](escalabilidade.svg)
- [Métricas e monitoramento](monitoramento.svg)
- [Logs centralizados](logs.svg)
- [Fluxo de transação](transacoes.svg)
- [Autenticação e MFA](identidade.svg)
- [CI e qualidade](ci-cd.svg)
- [Backup e recuperação](recuperacao.svg)

## Atlas original preservado

# CJ Bank — Diagramas profissionais de arquitetura

> **Arquivos Draw.io/SVG desenhados em 03/11/2026 para o Compose base.** O novo modo web HTTPS validado em 14/11/2026 **ainda não foi redesenhado nas cinco páginas editáveis**; sua topologia atual está apresentada em [HTTPS_LOCAL_CJBANK.md](../HTTPS_LOCAL_CJBANK.md) (diagrama Mermaid), e as portas atuais no [guia de arquitetura](../ARCHITECTURE_CURRENT.md). Nenhum recurso AWS foi acrescentado.

## Arquivos

- [**Arquitetura CJ Bank — Draw.io editável**](CJ-Bank-Arquitetura-Atual.drawio): arquivo com cinco páginas, todos os painéis, containers, textos, tags e conectores nativos editáveis.
- [**Prévia vetorial SVG — página 1**](CJ-Bank-Arquitetura-Atual.svg): referência rápida da visão geral.

## Adendo de arquitetura HTTPS (não altera o .drawio legado)

No modo de domínio local, `https://cjbank.com` resolve para `127.0.0.1:443` via `/etc/hosts`; o tráfego entra no `tls-edge` (Nginx TLS) e passa ao `firewall:8082` e `gateway:80`. O overlay HTTPS remove as publicações HTTP `8080/8090` do host; a CA é privada e confiada somente pelo Debian/Firefox configurado. **As figuras de 03/11 ainda apresentam as portas HTTP base**, portanto não use a imagem histórica para comprovar exposição real no modo HTTPS. O diagrama atualizado pode ser visualizado diretamente no GitHub no [guia de validações](../HTTPS_LOCAL_CJBANK.md).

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

