# Melhorias planejadas — backlog consolidado

[Índice](README.md) · [Documentação](../README.md) · [Projeto](../../README.md)

Auditoria de 17/11/2026, [revisão bebf532](https://github.com/joao-henrike/CJ-PROJECT/commit/bebf532ab77d4df23e0f8439bb2086ebe366dc3b). Registro das atualizações previstas, não declaração de execução. P0: bloqueio imediato; P1: robustez; P2: evolução. Fechar itens com código, testes e evidência por SHA. Manter escopo acadêmico e dados fictícios.

## P0 — estabilização e publicação web

- [ ] CI-01 Corrigir cadeia Expo/Metro e lockfile sem downgrade indiscriminado nem desabilitar auditoria. [CI auditada](https://github.com/joao-henrike/CJ-PROJECT/actions/runs/44201882960): 26 ocorrências high (não necessariamente 26 CVEs), quatro jobs aprovados, job principal falhou.
- [ ] CI-02 Reexecutar bundles Android/Web, corretude estática, parsing de manifests e smoke de rede/gateway que ficaram SKIP.
- [ ] PUB-01 Vitrine pública claramente identificada como projeto acadêmico fictício, sem coleta de CPF, credenciais, dados bancários ou dinheiro real.
- [ ] PUB-02 Ambiente interativo isolado com dados e contas sintéticos, inicialmente restrito a convidados autorizados.
- [ ] PUB-03 Domínio autorizado, TLS público, túnel de saída e verificação de CA privada no origin; sem port forwarding.
- [ ] PUB-04 Separar origem pública, callbacks, cache, rate limiting sob proxy confiável e controle de acesso; bloquear rotas internas e administrativas.
- [ ] PUB-05 Revisar autenticação, autorização, privacidade, logs, limites e rollback; testar de rede externa antes da liberação. Nunca expor bancos, Docker socket, SSH, métricas ou painéis operacionais.

## P1 — observabilidade e MITRE

- [ ] OBS-01 Exporter Nginx; painéis de gateway, firewall, saturação e expiração TLS.
- [ ] OBS-02 Dashboard MariaDB dedicado via Zabbix; validar Agent 2, itens, permissões e datasource.
- [ ] OBS-03 Validar coleta por réplica (DNS SD já presente), logs e dados reais dos cinco dashboards/42 painéis.
- [ ] OBS-04 Notificações externas Alertmanager e teste de entrega/resolução.
- [ ] OBS-05 Telemetria de handshake PQC e histórico/métricas do autoscaler.
- [ ] MITRE-01 Integrar overlay opcional; corrigir rede estática e secret/token.
- [ ] MITRE-02 Integração Alertmanager/Zabbix, testes, correlação temporal, dashboard, retenção e falsos positivos. Mapeamentos são hipóteses, não detecção comprovada.
- [ ] OPS-01 Renovação agendada de certificado; start já tem renovação condicional.
- [ ] OPS-02 Validar login/dashboard no Firefox, SMTP, SMS e OAuth quando configurados.
- [ ] OPS-03 Readiness Payments/Accounts, CSP/HSTS; confirmar em runtime correção de headers duplicados já configurada.
- [ ] OPS-04 Revisão de segurança independente em ambiente autorizado.

## P1 — desempenho e resiliência

- [ ] PERF-01 Validar escala horizontal e scale-out, medir RPS/P95/P99, CPU, RAM, conexões, erros e locks em laboratório isolado.
- [ ] PERF-02 Concorrência real de transferências e workers em múltiplas réplicas, idempotência e integridade.
- [ ] PERF-03 EXPLAIN/benchmarks de índices e dimensionamento.
- [ ] PERF-04 Redis somente para cache compartilhado com consistência definida, não ledger/saldo/autorização.
- [ ] PERF-05 Autoscaler supervisionado, scale-in seguro, limites e persistência declarativa. Scale-out conservador já existe.

## P1 — backup, DR e HA

- [ ] DR-01 Backups automatizados MariaDB, PostgreSQL Zabbix, configurações, volumes essenciais, CA e segredos em armazenamento restrito.
- [ ] DR-02 Criptografia, retenção, cópia externa, integridade e alertas; restore automatizado exclusivamente em instância isolada.
- [ ] DR-03 Definir RPO/RTO, medir restore e testar DR. Runbook existe; recuperação comprovada pendente.
- [ ] HA-01 Failover automático gateway/borda TLS e redundância de hosts.
- [ ] HA-02 Replicação MariaDB, fencing e failover; não compartilhar volume entre escritores.
- [ ] HA-03 Redundância do monitoramento e PostgreSQL Zabbix; testes de falhas. DR antes de HA. [Detalhes](alta-disponibilidade.md).

## P1/P2 — segurança e PQC

- [ ] SEC-01 Comprovar handshake X25519MLKEM768 no origin; distinguir TLS público e TLS local.
- [ ] SEC-02 mTLS interno, certificados PQC conforme interoperabilidade e criptografia de campos/repouso com integridade.
- [ ] SEC-03 KMS/HSM, inventário, rotação, revogação, chaves públicas históricas e recuperação.
- [ ] SEC-04 E2EE só para fluxos compatíveis com autorização, contabilidade e auditoria.
- [ ] SEC-05 Avaliar assinatura no commit e consentimento; atestação ML-DSA na consulta não fornece essas garantias.
- [ ] SEC-06 Revisão de segredos e política criptográfica. [PQC](evolucao-pos-quantica.md).

## P2 — experiência web/mobile

- [ ] UX-01 Auditar telas/estados, moodboard e design system original com as 22 referências.
- [ ] UX-02 Redesign web login/cadastro, dashboard, extrato/insights, Pix, transferências, pagamentos, cartões, perfil, segurança e console.
- [ ] UX-03 Redesign Expo, componentes, microinterações, responsividade e acessibilidade.
- [ ] UX-04 Testes de navegador, estados, prevenção de duplo clique e atualização consciente dos snapshots.
- [ ] MOB-01 HTTPS/confiança no dispositivo, builds nativos e testes Android/iOS físicos.
- [ ] MOB-02 NFC NDEF real em hardware compatível com pagamento fictício; sem EMV/dinheiro real, Expo Go não executa NFC nativo.
- [ ] MOB-03 E2E, acessibilidade, rede instável e distribuição controlada. [Redesign](redesign-frontend.md).

## P2 — Kubernetes e validação

- [ ] K8S-01 Manifests, registry, imagens versionadas, storage, Secrets, probes e NetworkPolicies.
- [ ] K8S-02 TLS Ingress e HPA/metrics-server.
- [ ] K8S-03 Prometheus, Grafana, Zabbix/PostgreSQL, Alertmanager, Loki e Alloy.
- [ ] K8S-04 Cluster de laboratório, testes de falhas, escala, restore e rollback. Compose continua modo operacional. [Kubernetes](../arquitetura/kubernetes.md).
- [ ] FINAL-01 Validação integrada e documentação de evidências por SHA; SKIP não é PASS.

## Propostas complementares (não compromissos anteriores)

Circuit breaker/timeouts/retries seguros, OpenTelemetry/Tempo, Vault ou equivalente, migrações versionadas, Playwright, k6, Trivy, SonarQube, SBOM, GitOps, SAST/SCA e feature flags. Avaliar benefício e complexidade (KISS).

## Publicação web mantendo execução local

**Modo LAN:** [DNS específico e borda HTTPS opcional](../instalacao/lan-https.md) versionados para dispositivos de laboratório autorizados, sem compra de domínio ou alteração do frontend. Validação em outro dispositivo pendente; não substitui a publicação pública.

**Atualização:** optou-se por não adquirir domínio. [Modo de vitrine isolada via Quick Tunnel](../instalacao/publicacao-web.md) usa URL HTTPS temporária terminada em trycloudflare.com. PUB-01 possui implementação versionada com Compose complementar, vitrine e cloudflared dedicados; validação externa ainda pendente. Para PUB-02 a PUB-05 continua necessária a preparação e validação do ambiente interativo restrito; não publicar sistema privado diretamente.

Decisão de 17/11/2026: disponibilizar CJ BANK remotamente, mantendo execução e dados locais. O domínio cjbank.com atualmente é um alias em /etc/hosts, não prova de controle do domínio público real. Utilizar somente domínio adquirido/autorizado. GitHub permanece privado.

Arquitetura: visitante HTTPS → Cloudflare (certificado público, proteção e política de acesso) → túnel de saída cloudflared → origin HTTPS da demo local → TLS Edge → firewall → gateway → frontend/APIs → banco sintético. Monitoramento e administração privados.

1. Corrigir bloqueios CI; preparar instância de demonstração isolada, com volumes, segredos e contas sintéticos próprios. Separar vitrine institucional estática sem formulários/credenciais (pública após revisão) da aplicação interativa, inicialmente restrita a convidados por identidade.
2. Domínio autorizado para vitrine e subdomínio para demo. Quick Tunnel temporário somente para vitrine estática de teste: URL aleatória e sem SLA. Não encaminhar a stack atual sem controles.
3. Criar Cloudflare Tunnel nomeado, rota HTTPS só para origin de demo, política Access antes de iniciar conector; validar JWT do Access no conector/origin. Não abrir portas do roteador.
4. CA Pool com certificado público da CA privada e Origin Server Name correspondente ao SAN do origin; manter validação TLS. Não enviar chave privada. O start local força PORTAL_BASE_URL e GOOGLE_CALLBACK_URL para cjbank.com; adaptar modo demo separadamente sem sobrescrever configuração/segredos atuais. Revisar cookies, redirects, CORS, IP real de proxies confiáveis, cache de respostas autenticadas e desabilitar integrações externas desnecessárias.
5. Testar de outra rede: acesso autorizado/negado, HTTPS, superfícies privadas, autorização, dados fictícios, limites, logs e falha segura. Parar/revogar túnel como rollback sem apagar volumes.
6. Monitorar recursos, latência e incidentes. Host desligado ou sem internet torna demo indisponível. Túnel não substitui backup, HA ou revisão da aplicação.

Critério de conclusão: URL autorizada testada externamente, TLS válido, somente superfícies aprovadas, evidência por SHA. Não receber dinheiro real, senhas pessoais ou documentos reais. Não publicar aplicação interativa anônima sem revisão de segurança, limitação de abuso e ambiente descartável. Nenhum DNS, túnel ou instalação no host foi executado nesta revisão.

Referências: [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/get-started/), [Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/), [origens HTTPS](https://developers.cloudflare.com/tunnel/troubleshooting/https-origins/).
