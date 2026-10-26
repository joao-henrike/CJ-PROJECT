# Registro de riscos técnicos — Banco Aurora

## Escopo

Este registro cobre a demonstração **local** em Docker Compose. Probabilidade e impacto são avaliações qualitativas do laboratório, não uma certificação de risco nem uma avaliação regulatória. Os riscos são revisados depois de cada alteração relevante.

Escala: probabilidade **Baixa / Média / Alta**; impacto **Médio / Alto / Crítico**. O risco residual permanece elevado quando a mitigação ainda precisa ser testada.

| ID | Cenário e consequência | Prob. | Impacto | Controles existentes | Tratamento / evidência necessária | Estado |
|---|---|---|---|---|---|---|
| R-01 | Falha do PC/daemon interrompe toda a demonstração | Média | Crítico | Réplicas e restart policies recuperam falhas de processos | Limitação aceita no escopo local; não declarar HA entre hosts | Aceito para demonstração |
| R-02 | Perda/corrupção de dados PostgreSQL | Média | Crítico | Volume persistente; scripts de backup, validação do archive e restauração; teste em DB temporário | Executar `scripts/test-backup-restore.sh`; manter cópia separada do PC para recuperação de desastre real | Mitigação implementada; validação pendente |
| R-03 | Uso indevido do Docker socket permite controle privilegiado do host | Média | Crítico | Autoscaler desligado por padrão; documentação de privilégio; socket Alloy necessário para discovery de logs | Manter autoscaling como opt-in; avaliar socket proxy com allowlist; não expor socket via TCP | Aberto — residual alto |
| R-04 | Dashboards ou alertas não refletem labels reais e ocultam degradação | Média | Alto | Consultas corrigidas para jobs e labels Docker; alertas para alvos ausentes | Validar queries em Prometheus e testar regras com `promtool` | Código corrigido; CI pendente |
| R-05 | Autoscaler escala em excesso, tarde ou não escala | Média | Alto | Histerese, cooldown, limites de réplicas, validação de métricas e janela de RPS configurável | Executar `scripts/test-autoscaling.sh` pelo override de CI; revisar resultados sob cargas distintas | Teste adicionado; CI pendente |
| R-06 | Alerta existe mas ninguém recebe notificação | Alta | Alto | Alertmanager e interface local do Zabbix/Grafana | Configurar integração de notificação apenas se houver requisito; para demo, inspecionar UI e validar estados firing/resolved | Aberto; limitação documentada |
| R-07 | Rate-limit por IP não é distribuído entre réplicas de firewall | Alta | Alto | Nginx limita tentativas antes do backend em cada réplica | Para qualquer uso remoto futuro, planejar limite compartilhado ou na aplicação e testar bypass/limites; não tratar limite local como proteção distribuída | Aberto |
| R-08 | Dependências Node sem lockfile versionado reduzem reprodutibilidade; vulnerabilidades podem passar despercebidas | Média | Alto | CI gera package-lock resolvido como artefato, executa npm audit e Trivy para imagens próprias | Revisar artefatos; depois versionar o lockfile e decidir gate de CI após triagem de falsos positivos/correções | Mitigado parcialmente; revisão pendente |
| R-09 | Logs preenchem o disco do PC | Média | Alto | Rotação Docker json-file limitada por container a 10 MB × 3 arquivos; log centralizado em Loki | Monitorar uso dos volumes, retenção do Loki e espaço livre | Mitigado parcialmente |
| R-10 | Alertas por padrões de log têm falsos positivos/negativos | Média | Alto | Alloy, Loki, Zabbix e contagens por categoria | Tratar alertas como sinais, ajustar limites com baseline e revisar padrões quando formato de log mudar | Aberto |
| R-11 | Exposição acidental de interfaces/dados via rede local | Baixa | Crítico | Portas de aplicação presas ao loopback; redes Docker segmentadas; firewall HTTP | Manter HTTP apenas para localhost; nunca publicar a stack na LAN/Internet sem um desenho de acesso/TLS específico | Mitigado para laboratório local |
| R-12 | Compromisso de dados através de secrets locais | Média | Alto | `infra/.env` ignorado pelo Git; variáveis obrigatórias; segredos distintos | Usar permissões de arquivo `0600`, não anexar .env a issues/logs e rotacionar valores compartilhados por engano | Aberto |
| R-13 | Registros de risco, vulnerabilidades e conformidade incompletos | Alta | Alto | Documentação de controles e cenário de incidente; este registro inicial | Completar probabilidade/impacto formalmente com a equipe, testes de vulnerabilidade, evidências e cinco visões do dashboard | Em andamento |
| R-14 | A interface não oferece gerenciamento visual de chaves Pix | Alta | Médio | Endpoints protegidos na Accounts API e documentação da API | Implementar tela e testes de experiência; não anunciar recurso de UI ainda inexistente | Aberto |
| R-15 | O simulador é confundido com banco real | Baixa | Crítico | Avisos explícitos: ledger fictício e sem SPI/DICT; segredo fictício apenas no laboratório | Preservar avisos em README e telas; não adicionar credenciais ou pagamentos reais | Mitigado no escopo acadêmico |

| R-16 | Thresholds e SLIs não representam tráfego normal se não houver baseline | Média | Alto | Coletor versionado `scripts/collect-baseline.py`; artefato CI de 60 s | Capturar baseline representativa de vários perfis/janelas e ajustar alertas com evidência, não só amostra curta de CI | Implementado; baseline representativa pendente |

## Critérios de encerramento

Um risco não é considerado encerrado apenas porque há código ou documentação. Encerramento exige evidência reexecutável, resultado do teste e responsável pela revisão. Este registro não afirma conformidade PCI DSS, LGPD, Banco Central ou certificação de segurança.
