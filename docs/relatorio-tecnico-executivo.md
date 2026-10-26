# Relatório técnico-executivo — Banco Aurora

**Escopo:** revisão do projeto local Docker Compose, branch `feat/zabbix-observability`.  
**Natureza:** protótipo/simulação acadêmica de arquitetura bancária, observabilidade e resposta a incidentes.  
**Status da evidência:** as automações e os controles abaixo estão implementados no código; aprovação final depende do run verde da CI mais recente e da revisão dos artefatos de segurança. Este relatório não afirma que testes ainda em execução já passaram.

## 1. Resumo executivo

O Banco Aurora demonstra a separação de responsabilidades entre interface, autenticação, contas/transferências, pagamentos, entrada HTTP e dados. A topologia atual roda em um único computador por Docker Compose. O projeto adiciona segmentação de rede, réplicas locais de serviços, balanceamento Nginx, autoescalonamento opcional e uma pilha de observabilidade que combina métricas, logs e disponibilidade.

A arquitetura melhora a visibilidade de falhas em comparação com um sistema sem métricas/logs centralizados, mas **não é um sistema bancário real e não tem alta disponibilidade entre hosts**. O host Docker e os bancos persistentes são pontos únicos de falha. Não existe conexão real ao SPI/DICT ou processamento de dinheiro real; Pix e pagamentos pertencem ao ambiente fictício.

## 2. Arquitetura e fluxos

A aplicação é servida pela entrada local `127.0.0.1:8080`. O fluxo normal é navegador → `edge-lb` → réplicas do firewall HTTP → gateways Nginx → frontend ou APIs. O firewall concentra filtros de métodos, tamanho de payload, limite de taxa e ocultação de rotas internas. O gateway aplica roteamento por prefixo e balanceamento entre réplicas descobertas via DNS do Docker.

As cinco redes Compose são:

| Rede | Papel |
|---|---|
| `edge_net` | entrada local, firewalls e gateways |
| `client_net` (interna) | gerador sintético, alcançando o firewall sem bypass direto |
| `bank_net` | frontend, APIs, gateway e coleta de métricas |
| `data_net` (interna) | PostgreSQL e somente os serviços SQL autorizados |
| `observability_net` | Prometheus, Grafana, Loki, Alloy, exporters e Zabbix |

O PostgreSQL transacional é único. O `postgres-exporter` utiliza uma role restrita para leitura de estatísticas. Os serviços de autenticação e contas precisam de SQL; gateway e serviço de pagamentos não acessam o banco diretamente.

## 3. Operação e observabilidade

- **Prometheus:** descobre réplicas, coleta métricas de requisição/latência, falhas de autenticação, transações, containers e PostgreSQL.
- **Grafana:** o dashboard operacional inicial contém saúde, transações, latência, CPU, memória e logs. O dashboard `governance.json` organiza cinco visões: executiva, infraestrutura/desempenho, segurança/incidentes, vulnerabilidades/riscos e governança/conformidade.
- **Alloy → Loki:** coleta stdout/stderr e mantém logs consultáveis. O pipeline evita usar Prometheus como armazenamento de logs.
- **Zabbix:** executa health checks e consulta o Loki para transformar logs em contagens por categoria; não é um SIEM e os padrões de texto podem gerar falsos positivos/negativos.
- **Alertmanager:** recebe alertas Prometheus, mas a configuração atual não envia notificações externas. A visibilidade local na interface não equivale a entrega por e-mail/chat.

As consultas Grafana e as regras Prometheus foram corrigidas para usar o nome do job frontend e rótulos Docker Compose, além de diferenciar falha de scrape, ausência total de alvo e perda de uma das réplicas. A validação efetiva de cada consulta deve ser conferida na interface local após uma execução limpa da stack.

## 4. Controles de hardening e dados

Implementado no repositório:

- portas da aplicação vinculadas a loopback; segmentos de rede internos para clientes e dados;
- bloqueio de métodos não permitidos, limites por IP, limite de corpo, negação de rotas de métricas e arquivos sensíveis na borda;
- segredos configurados por variáveis locais ignoradas pelo Git;
- logs de proxy com normalização de rotas que poderiam conter identificadores; sem query strings nos logs de acesso;
- limites explícitos de CPU/memória para serviços Compose e rotação de logs Docker de 10 MB por arquivo, até três arquivos por container;
- scripts de backup PostgreSQL em formato custom, validação do archive, retenção local limitada e restauração com confirmação explícita;
- teste de backup/restore que restaura em um banco temporário e compara contagem de clientes;
- relatórios npm audit e Trivy para revisão da árvore de dependências do frontend e imagens próprias.

Os relatórios de dependências e de imagem estão configurados como **informativos/não bloqueantes** nesta rodada: os comandos de audit/scanner não falham a CI por achados, para permitir triagem inicial. O último artefato precisa ser revisado por uma pessoa; não trate ausência de findings corrigíveis como prova de ausência de vulnerabilidades.

### Limites de segurança a considerar

O autoscaler e o Alloy usam `/var/run/docker.sock`; um mount somente-leitura não limita as operações autorizadas pela API Docker. O autoscaler fica desativado por padrão, mas o acesso do Alloy também é privilegiado. Outras lacunas incluem ausência de failover do PostgreSQL, limite por IP não compartilhado entre réplicas, tráfego interno HTTP sem TLS e ausência de notificações externas. Estes riscos estão explicitados em [Registro de riscos](registro-de-riscos.md).

## 5. Testes automatizados implementados

A CI está preparada para executar:

| Teste | O que comprova |
|---|---|
| `promtool test rules` | regras de alerta reagem a séries sintéticas, incluindo perda de capacidade |
| `test-firewall.sh` e `test-network.sh` | borda HTTP, isolamento de redes, IPAM, réplicas e targets saudáveis |
| `test-load-balancing.sh` | requests reais alcançam pelo menos dois upstreams frontend |
| `smoke-test.sh` | caminhos de cadastro/autenticação, saldo, transferências, pagamentos, extrato e comprovante |
| `test-incident-replica-failure.sh` | para uma réplica, observa o alerta, restaura o serviço e imprime MTTD/MTTR |
| `test-backup-restore.sh` | valida backup e recuperação em banco temporário |
| `test-autoscaling.sh` | tenta escala de 2 para 3 réplicas e retorno a 2 com limiares acelerados |

Os testes de autoscaling e incidente são testes de integração reais, não somente validação de YAML. Contudo, só devem ser reportados como **aprovados** após a CI mais recente concluir sem falhas. Os valores MTTD/MTTR devem ser copiados da saída do próprio teste, nunca estimados neste relatório.

## 6. Riscos priorizados

| Prioridade | Risco | Ação recomendada |
|---|---|---|
| Crítica | host Docker único; PostgreSQL sem réplica/failover | declarar o limite local, testar restore e manter uma segunda cópia offline |
| Crítica | acesso aos sockets Docker | manter autoscaler opt-in, restringir quem pode executar a stack e avaliar socket proxy allowlisted |
| Alta | notificação externa ausente | configurar e testar canal de alertas somente se fizer parte do requisito |
| Alta | scanner apenas informativo e findings não triados | revisar artefatos e decidir critérios de bloqueio após resolver falsos positivos e vulnerabilidades corrigíveis |
| Alta | ausência de baseline representativa | capturar carga normal por um período acordado e ajustar thresholds com evidência |
| Alta | rate limit local por IP | avaliar limite compartilhado ou controle na camada de aplicação antes de qualquer exposição remota |
| Média/alta | risco e conformidade não publicados como métricas dinâmicas | manter registro versionado; integrar dados estruturados só se houver requisito real |

## 7. Critérios de aceite finais

Considerar esta rodada validada quando: (1) o último run do PR terminar verde; (2) os artefatos npm audit/Trivy forem revisados e documentados; (3) os testes de incidente imprimirem MTTD/MTTR reais e terminarem com recuperação; (4) backup e restore terminarem com sucesso; (5) os dois dashboards forem carregados sem erro e as consultas forem inspecionadas numa instância Grafana; (6) os riscos aceitos forem apresentados com seus responsáveis e critérios de fechamento.

Este documento não representa atestado de conformidade PCI DSS, LGPD, Banco Central nem pentest independente.
