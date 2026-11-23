# CJ BANK — Auditoria funcional e prioridades de evolução

**Data da análise:** 23/11/2026  
**Repositório:** https://github.com/joao-henrike/CJ-PROJECT  
**Referência examinada:** `main` no commit `8e98f0db62f7ddaa72f380089b90c0ae9705e0a0` (20/11/2026 UTC)  
**Natureza:** auditoria estática de código, contratos, configurações, testes e documentação; **não** foi realizada uma nova execução integral da stack Docker neste levantamento.  
**Escopo:** funcionalidades bancárias *fictícias*, frontend web, mobile, autenticação, painel gerencial, PQC, escalabilidade, observabilidade, continuidade, acesso remoto e critérios de aceite.

> **Leitura correta dos estados.** **Implementado / validar** = código existe, mas a integração no ambiente-alvo ainda necessita de prova atual. **Parcial** = parte significativa existe, mas a funcionalidade ainda não fecha seu fluxo pretendido. **Ausente no escopo auditado** = não foi identificada implementação completa nos módulos/rotas analisados; não prova inexistência absoluta em arquivos não examinados. **Condicional** = depende de serviço externo ou instalação específica. **Proposta** = evolução opcional, não requisito assumido para laboratório. Itens do roadmap anterior podem ter sido implementados depois da data em que ele foi escrito.

## 1. Sumário: principais lacunas concretamente identificadas

1. **Notificações do dashboard:** `apps/frontend/public/assets/js/dashboard.js` cria `notificacoes: []` e `alertas: []` ao adaptar os dados reais. Há interface de notificações, mas falta alimentar essa interface com eventos.
2. **Perfil:** `apps/frontend/public/assets/js/perfil.js` preenche campos de e-mail/telefone com “Não informado pela API atual”, embora `GET /api/accounts/security/settings` já exponha dados de contato.
3. **Pagamento de boletos:** `apps/frontend/public/assets/js/pagamentos.js` recebe referência, beneficiário e valor manualmente; o código declara não consultar boletos externos. A operação é apenas demonstrativa.
4. **Recuperação de senha:** há troca autenticada de senha, mas nenhum fluxo completo de “esqueci minha senha” foi identificado nas rotas de Auth examinadas.
5. **Mobile:** aplicativo Expo possui fluxos bancários e NFC em código, mas a prova E2E em hardware real, a paridade de segurança com a web e a distribuição permanecem pendentes.
6. **Alta disponibilidade:** duas réplicas de APIs/frontend não eliminam os pontos únicos de falha da borda e do MariaDB. `gateway-standby` exige comutação manual.
7. **Backups/DR:** há runbook de dump/restore, mas não solução completa de agendamento, armazenamento protegido, restauração automatizada e RPO/RTO comprovados.
8. **Observabilidade:** dashboards e regras estão versionados; a coleta por todas as réplicas, o funcionamento dos painéis, a notificação externa e a cobertura de gateway/firewall requerem trabalho.
9. **PQC:** ML-DSA/ML-KEM e TLS híbrido existem em modo experimental, mas mTLS interno, KMS/HSM, rotação e prova criptográfica no commit não existem como solução completa.
10. **CI e aceite:** há suíte ampla e scripts de benchmark, mas nenhuma nova execução integral aprovada foi comprovada nesta auditoria para o commit de referência.

## 2. Autenticação, identidade e conta

| ID | Funcionalidade | Estado | Lacuna / critério necessário |
|---|---|---|---|
| AUT-01 | Login local, JWT e sessão persistida | Implementado / validar | Comprovar login, persistência, expiração e revogação na URL HTTPS atual em browser real. |
| AUT-02 | Cadastro com confirmação de e-mail | Condicional | Exige SMTP válido; testar envio, reenvio, expiração, tentativas e provisionamento após OTP. |
| AUT-03 | Retomada do OTP após recarregar cadastro | Parcial | `cadastro.js` mantém challenge no estado da página; recarga interrompe a continuidade da etapa. |
| AUT-04 | Google OAuth | Condicional | Integrar credenciais/callback válidos e testar o fluxo completo; não presumir ativo só por existir endpoint. |
| AUT-05 | Recuperação de senha/conta | Ausente no escopo auditado | Implementar solicitação, verificação, troca segura e invalidação de sessões. |
| AUT-06 | Troca autenticada de senha | Implementado / validar | Confirmar efeitos em sessões existentes e tratamento de erros na UI. |
| AUT-07 | MFA TOTP para operações financeiras | Implementado / validar | Confirmar ativação, uso único, operações protegidas e experiência nas duas interfaces. |
| AUT-08 | MFA obrigatório em cada login de cliente | Ausente no escopo auditado | É evolução distinta do MFA transacional e do step-up administrativo. |
| AUT-09 | Recuperação segura de fator MFA | Ausente no escopo auditado | Criar fluxo para perda de autenticador sem enfraquecer a autenticação. |
| AUT-10 | Verificação do telefone | Condicional | Exige `SMS_PROVIDER_URL`/`SMS_PROVIDER_TOKEN`; testar provedor, cotas, expiração e falhas. |
| AUT-11 | Gestão de sessões e histórico de acesso | Implementado / validar | Testar múltiplos dispositivos, revogação e atualização visível na UI. |
| AUT-12 | Dados pessoais da conta na web | Parcial | Corrigir campos apresentados como indisponíveis embora a API de segurança exponha contatos. |
| AUT-13 | Agência e metadados de conta | Parcial | Dashboard apresenta “Agência não informada pelo backend”; alinhar contrato e exibição ou assumir ausência como decisão de produto. |

**Evidências:** `apps/backend/auth-service/auth_service/routes.py`; `apps/backend/accounts-api/accounts_api/banking_extras.py`; `apps/frontend/PAGINAS_E_CONTRATOS.md`; `apps/frontend/public/assets/js/perfil.js`; `apps/frontend/public/assets/js/dashboard.js`.

## 3. Operações bancárias simuladas

| ID | Funcionalidade | Estado | Lacuna / critério necessário |
|---|---|---|---|
| FIN-01 | Saldo, extrato, comprovante e transferências internas | Implementado / validar | Completar E2E web/mobile, inclusive conta bloqueada, saldo insuficiente, 401/403/404 e replays. |
| FIN-02 | Ledger transacional e idempotência | Implementado / validar | Comprovar concorrência multirréplica e integridade após timeouts e falhas. |
| FIN-03 | Pix com chaves CPF/e-mail/aleatória/telefone | Implementado / condicional | Testar múltiplas chaves, exclusão e requisitos de e-mail/telefone verificados. |
| FIN-04 | Pix QR Code de laboratório | Ausente no fluxo auditado | Criar geração, exibição, leitura e confirmação de payload fictício validado. |
| FIN-05 | Pix copia e cola de laboratório | Ausente no fluxo auditado | Criar payload, leitura, confirmação de destino/valor e controles de duplicidade. |
| FIN-06 | Pix interbancário / SPI / DICT reais | Fora de escopo | Banco acadêmico não movimenta dinheiro real; não classificar como defeito do laboratório. |
| FIN-07 | Pagamento demonstrativo | Implementado / validar | Confirmar fluxo web/mobile e gravação única no ledger. |
| FIN-08 | Leitura e validação de boleto/código de cobrança | Parcial | O código atual é referência livre; beneficiário e valor são inseridos manualmente. |
| FIN-09 | Pagamentos agendados/recorrentes | Ausente como produto próprio | Agendamentos atuais são de transferências; pagamentos recorrentes requerem nova modelagem. |
| FIN-10 | Transferências agendadas | Implementado / validar | Worker usa persistência e `SKIP LOCKED`; testar reinício, cancelamento, corrida e reserva de saldo. |
| FIN-11 | Extrato avançado e exportação | Proposta / parcial | Evoluir filtros de período/valor/status/texto e saída CSV/PDF se forem objetivos do produto. |
| FIN-12 | Insights financeiros | Ausente como módulo completo | Gráficos de receitas, despesas, categorias, séries e comparação de períodos. |
| FIN-13 | Depósito/cash-in de demonstração | Ausente como jornada completa | Criar mecanismo autorizado e auditável de aporte fictício, sem operações reais. |
| FIN-14 | Conciliação/fechamento recorrente do ledger | Parcial | Há integridade transacional e rotinas de verificação; falta processo periódico com gestão de divergências. |
| FIN-15 | Cartões virtuais demonstrativos | Implementado | Emissão, listagem e bloqueio; não geram PAN/CVV nem representam cartões EMV. |
| FIN-16 | Gestão avançada de cartões | Ausente no escopo auditado | Limites por cartão, validade/renovação e histórico por instrumento são evoluções opcionais. |
| FIN-17 | Comprovante exportável/compartilhável | Parcial | Existe consulta e assinatura opcional; falta experiência completa de exportação e verificação pelo cliente. |

**Evidências:** `apps/backend/accounts-api/accounts_api/routes.py`; `pix.py`; `cards.py`; `banking_extras.py`; `apps/backend/payments-service/payments_service/routes.py`; `apps/frontend/public/assets/js/pagamentos.js`.

## 4. Frontend web e experiência do cliente

| ID | Funcionalidade | Estado | Lacuna / critério necessário |
|---|---|---|---|
| WEB-01 | Dashboard com notificações | Parcial confirmado | Adaptador retorna `notificacoes: []` e `alertas: []`; conectar eventos reais e estados de leitura. |
| WEB-02 | Preferências de alertas | Parcial | Preferências são persistidas; falta fluxo completo de geração/entrega de avisos transacionais. |
| WEB-03 | Exibição de contatos no perfil | Parcial confirmado | Ligar `security/settings` aos campos de apresentação, sem textos fixos incorretos. |
| WEB-04 | Consistência de saldos e estado | Implementado / validar | Testar atualização após operações, saldos reservados, bloqueios e erros de API. |
| WEB-05 | Design system único | Parcial | Páginas têm CSS e JavaScript separados; não há redesign geral consolidado. |
| WEB-06 | Modernização completa das telas | Proposta | Redesign de dashboard, Pix, transferências, pagamentos, cartões, perfil e área gerencial. |
| WEB-07 | Experiência do `app.html` histórico versus páginas específicas | Parcial | Evitar diferenças entre duas experiências de navegação/contratos que coexistem no projeto. |
| WEB-08 | Fluxos de erro e prevenção de duplicidade | Parcial / validar | Testar carregamento, timeout, clique duplo, retry e atualização após confirmação. |
| WEB-09 | Acessibilidade ponta a ponta | Parcial / validar | Cobrir teclado, foco, leitores de tela, mensagens de erro e responsividade. |
| WEB-10 | Automação E2E de navegador | Não validado | Acrescentar/rodar testes reais de navegação e fluxos além dos contratos estáticos. |

**Evidências:** `apps/frontend/PAGINAS_E_CONTRATOS.md`; `apps/frontend/README.md`; `apps/frontend/public/assets/js/dashboard.js`; `perfil.js`; `docs/roadmap/redesign-frontend.md`.

## 5. Mobile, Expo e NFC

| ID | Funcionalidade | Estado | Lacuna / critério necessário |
|---|---|---|---|
| MOB-01 | Login/cadastro, saldo, Pix, transferências, pagamento e cartões | Implementado / validar | Confirmar E2E em uma build instalada no telefone. |
| MOB-02 | Expo/Metro local e WAN | Parcial | Scripts com dois Quick Tunnels existem; validar API, Metro, deep link e app físico no mesmo ciclo. |
| MOB-03 | Development Build Android | Não validado | Instalar build com dependências nativas e executar jornada real. |
| MOB-04 | Build iOS e distribuição | Não validado | Verificar compilação, permissões, assinatura e instalação em aparelho compatível. |
| MOB-05 | Leitura e escrita de etiquetas NFC NDEF | Implementado / validar | Testar permissões, dispositivo/etiqueta incompatível, leitura, gravação e falhas físicas. |
| MOB-06 | Pagamento NFC de laboratório | Experimental | Comprovar confirmação, idempotência, MFA e lançamento do ledger após leitura NDEF. Não é EMV. |
| MOB-07 | Gestão de segurança equivalente à web | Parcial | Mobile não expõe integralmente gestão TOTP, sessões, contatos, telefone e histórico de acesso. |
| MOB-08 | Transferências agendadas na UI mobile | Parcial | Backend existe; não foi identificada jornada mobile equivalente completa. |
| MOB-09 | Rede intermitente | Não validado | Testar troca Wi-Fi/4G, perda de conexão, timeout e reentrada sem pagamento duplo. |
| MOB-10 | Acessibilidade em dispositivo real | Parcial / validar | Testes TalkBack/VoiceOver, foco, tamanhos de fonte e preferências de movimento. |
| MOB-11 | Atualização/distribuição controlada | Incompleto | Fluxo de build, versão, instalação e rollback não comprovado. |
| MOB-12 | Paridade visual com web | Parcial | Design system mobile presente; evolução visual completa ainda planejada. |

**Evidências:** `apps/mobile/App.js`, `app.json`, `package.json`, `README.md`; `scripts/start-cjbank-mobile-wan.sh`.

## 6. Console administrativo e controles de segurança

| ID | Funcionalidade | Estado | Lacuna / critério necessário |
|---|---|---|---|
| ADM-01 | RBAC manager/supervisor | Implementado / validar | Testar negação a cliente comum e revogação imediata da role. |
| ADM-02 | Step-up MFA e segregação de desbloqueio | Implementado / validar | Cobrir troca de sessão, expiração do step-up, aprovação por outra identidade e concorrência. |
| ADM-03 | Gestão de identidades de funcionários | Parcial | Roles concedidas por scripts de host; não há IAM de staff com fluxo próprio. |
| ADM-04 | Integração de protocolos/casos | Ausente | Referência de atendimento não é validada com sistema externo. |
| ADM-05 | Auditoria resistente à adulteração | Ausente | Eventos SQL existem, mas não trilha imutável/assinada externa. |
| SEC-01 | Hardening do Compose | Implementado / validar | Confirmar aplicação das políticas no runtime e revisões de dependências. |
| SEC-02 | CSP/HSTS e cabeçalhos sem duplicação | Parcial | Item no backlog; verificar headers efetivos antes de considerar corrigido. |
| SEC-03 | Política integrada de segredos | Parcial | Segredos em `infra/.env`; sem KMS/HSM, rotação automatizada e custódia especializada. |
| SEC-04 | Revisão independente de autorização/segurança | Não validado | Testar superfícies administrativas, sessão, autenticação e exposição WAN. |
| SEC-05 | Proteção de ambiente interativo público | Incompleto | Isolamento, identidade de visitantes, regras de proxy confiável e revisão antes de publicação. |

**Nota:** a proibição de consulta indiscriminada a saldos/extratos por gerentes é uma decisão deliberada de privacidade, **não** uma pendência.

**Evidências:** `apps/backend/accounts-api/accounts_api/admin.py`; `docs/aplicacao/console-gerencial.md`; `infra/docker-compose.security.yml`; `docs/roadmap/melhorias-planejadas.md`.

## 7. Criptografia pós-quântica

| ID | Funcionalidade | Estado | Lacuna / critério necessário |
|---|---|---|---|
| PQC-01 | ML-DSA-65 em comprovantes autorizados | Experimental / implementado | Provar integridade e verificação no runtime atual; ainda assina o estado consultado, não o commit. |
| PQC-02 | ML-KEM-768 e TLS híbrido | Experimental / implementado | Scripts de selftest e handshake exclusivo existem; provar em clientes reais suportados. |
| PQC-03 | Obrigatoriedade de handshake híbrido universal | Ausente | Há fallback clássico; evitar afirmar cobertura PQC de todos os clientes. |
| PQC-04 | Assinatura vinculada ao commit | Ausente | Vincular ato transacional, estado de ledger e assinatura à confirmação atômica. |
| PQC-05 | Prova independente de consentimento | Ausente | Comprovante do servidor não prova sozinho intenção do usuário. |
| PQC-06 | mTLS interno entre microsserviços | Ausente | Identidade mútua de serviço e gestão de certificados. |
| PQC-07 | Certificados PQC | Ausente | CA e certificado leaf continuam RSA no laboratório. |
| PQC-08 | E2EE | Ausente | Projetar apenas se compatível com autorização, contabilidade e auditoria. |
| PQC-09 | Criptografia de campos sensíveis | Ausente como solução abrangente | Proteger campos selecionados preservando consultas e integridade. |
| PQC-10 | KMS/HSM e custódia | Ausente | Seed é gerida no arquivo local de configuração. |
| PQC-11 | Rotação, revogação e catálogo de chaves históricas | Incompleto | Política de versões, confiança, exportação de públicas e recuperação segura. |
| PQC-12 | Telemetria do handshake | Ausente | Painéis atuais tratam assinaturas, não contagem de grupos TLS negociados. |

**Evidências:** `docs/seguranca/criptografia-pos-quantica.md`; `scripts/up-pqc.sh`; `scripts/test-pqc-tls.sh`; `infra/docker-compose.pqc.yml`.

## 8. Escalabilidade, resiliência e alta disponibilidade

| ID | Funcionalidade | Estado | Lacuna / critério necessário |
|---|---|---|---|
| SCL-01 | Réplicas de APIs e frontend | Implementado / validar | Provar tráfego por réplica, idempotência e distribuição sob concorrência. |
| SCL-02 | Balanceamento por Docker DNS | Implementado / validar | Comprovar comportamento com containers recriados ou indisponíveis. |
| SCL-03 | Failover do gateway | Parcial | `gateway-standby` existe, mas comutação não é automática. |
| SCL-04 | Redundância de TLS Edge/firewall | Ausente | Ambos ainda podem ser pontos únicos de falha. |
| SCL-05 | Replicação/failover MariaDB | Ausente | Primário único, sem HA automático e fencing. |
| SCL-06 | Redundância de Zabbix/PostgreSQL | Ausente | Stack de monitoramento não possui HA provada. |
| SCL-07 | Autoscaling por métricas | Parcial | Controlador no host faz simulação e scale-out supervisionado. |
| SCL-08 | Scale-in seguro e automático | Ausente | Não há redução autônoma completa das réplicas. |
| SCL-09 | Persistência declarativa da escala | Parcial | Ajustar configurações de réplicas após operação para sobreviver a redeploy. |
| SCL-10 | Fila durável de agendamentos | Implementado / validar | Não é broker genérico; testar coordenação de workers e recovery. |
| SCL-11 | Broker genérico de processamento assíncrono | Ausente | Pagamentos/transferências correntes seguem síncronos. |
| SCL-12 | Cache compartilhado/Redis | Ausente por decisão atual | Cache HTTP de assets existe; Redis deve ser justificado antes de entrar na arquitetura. |
| SCL-13 | Circuit breaker/política distribuída de retries | Proposta | Faltam mecanismos coordenados de degradação, backoff e limites por dependência. |
| SCL-14 | Capacidade homologada (RPS, P95/P99) | Não validado | Scripts de carga existem; não extrapolar resultados sem execução controlada. |
| SCL-15 | Otimização SQL comprovada | Parcial | Índices candidatos/EXPLAIN existem; validar ganhos e custo de escrita. |

**Evidências:** `docs/escalabilidade/evolucao.md`; `docs/escalabilidade/autoscaling.md`; `docs/roadmap/alta-disponibilidade.md`; `scripts/test-system-capacity.py`.

## 9. Observabilidade, alertas e MITRE

| ID | Funcionalidade | Estado | Lacuna / critério necessário |
|---|---|---|---|
| OBS-01 | Prometheus e exporters de host/container | Implementado / validar | Confirmar alvos UP e séries esperadas no runtime. |
| OBS-02 | Coleta individual por réplica | Implementado no desenho / validar | DNS discovery declarado; validar que cada réplica é observada separadamente. |
| OBS-03 | Exporter Nginx gateway/firewall | Ausente | Incluir métricas específicas de conexões, limites e saturação de borda. |
| OBS-04 | Alertas de expiração TLS | Incompleto | Falta monitoramento preventivo e renovação com teste de alerta. |
| OBS-05 | Grafana e cinco dashboards principais | Implementado / validar | Conferir importação real, compatibilidade de schema, consultas e painéis com dados. |
| OBS-06 | Dashboard dedicado ao MariaDB | Ausente | O template Zabbix não gera por si só painel especializado no Grafana. |
| OBS-07 | Zabbix Agent 2 e template MariaDB | Implementado / validar | Validar itens, privilégios, atualização e integração datasource. |
| OBS-08 | Bootstrap Zabbix idempotente | Corrigido no código | Na main atual, `host.update` preserva interfaces; validar a execução, sem reabrir erro histórico como código ausente. |
| OBS-09 | Loki/Alloy | Implementado / validar | Garantir ingestão, labels corretas, cobertura de serviços e retenção. |
| OBS-10 | Alertmanager | Parcial | Regras existem; receptor principal não entrega notificações externas comprovadas. |
| OBS-11 | Notificações externas de alertas | Ausente como integração validada | Configurar canal e provar firing/resolved, agrupamento e segurança. |
| OBS-12 | MITRE ATT&CK | Experimental / opt-in | Dataset e mapeamentos existem; correlações são hipóteses, não detecção provada. |
| OBS-13 | Integração MITRE na Compose padrão | Incompleto | Overlay usa rede/segredo específicos e não é plug-and-play. |
| OBS-14 | Correlação temporal avançada e falsos positivos | Ausente | Falta mecanismo de múltiplos eventos, retenção e avaliação de precisão. |
| OBS-15 | Tracing distribuído OpenTelemetry/Tempo | Ausente | Sem cadeia completa de spans entre gateway, APIs e banco. |
| OBS-16 | Telemetria do autoscaler | Incompleta | Persistência/histórico de decisões e painéis de resultado ainda não estão fechados. |
| OBS-17 | Telemetria de handshake PQC | Ausente | Medir grupo negociado de maneira própria e segura, separada dos recibos. |

**Evidências:** `monitoring/grafana/provisioning/`; `monitoring/zabbix/bootstrap.py`; `monitoring/mitre/README.md`; `docs/observabilidade/catalogo-de-telemetria.md`. Há **cinco dashboards versionados** no diretório principal consultado: overview, disponibilidade, transações, capacidade e PQC. O número de arquivos ou painéis **não comprova** funcionamento.

## 10. Backups, recuperação e continuidade

| ID | Funcionalidade | Estado | Lacuna / critério necessário |
|---|---|---|---|
| DR-01 | Backup lógico MariaDB | Procedimento documentado | Automatizar agendamento, integridade, proteção e verificação. |
| DR-02 | Backup PostgreSQL Zabbix | Procedimento documentado | Automatizar retenção/restore e separar credenciais. |
| DR-03 | Backup Grafana/Prometheus/Loki/Alloy | Parcial | Dumps SQL não incluem todo o estado dos volumes de observabilidade. |
| DR-04 | Backup seguro de CA, JWT, MFA e seed PQC | Parcial | Exige custódia restrita, cifragem e processo de recuperação. |
| DR-05 | Cópia externa e retenção | Ausente como solução integrada | Política automatizada de cópias, retenção e alertas. |
| DR-06 | Restore automatizado isolado | Ausente | Ensaiar reconstrução e verificação sem tocar nos volumes originais. |
| DR-07 | Disaster Recovery provado | Não validado | Testar perda total simulada, integridade/reconciliação e rollback. |
| DR-08 | RPO/RTO | Não medidos | Definir metas e demonstrar tempos reais de recuperação. |

**Evidência:** `docs/runbooks/BACKUP_RESTAURACAO.md`.

## 11. Publicação WAN, Kubernetes, CI e aceite

| ID | Funcionalidade | Estado | Lacuna / critério necessário |
|---|---|---|---|
| PUB-01 | Vitrine pública isolada | Implementada / validar | Compose e script existem; falta prova externa da execução específica. |
| PUB-02 | Demo bancária interativa remota | Parcial | Quick Tunnel para testes existe; falta demo separada com credenciais, volumes e acesso controlados. |
| PUB-03 | Domínio público estável | Ausente | `cjbank.com` é mapeamento local; `trycloudflare.com` temporário não é domínio permanente. |
| PUB-04 | Política de acesso da demo pública | Incompleta | Não publicar indiscriminadamente APIs e painel bancário; testar política de identidade e proxy. |
| PUB-05 | Publicação/rollback remoto homologados | Parcial | Scripts existem; faltam processos de release e testes externos controlados. |
| K8S-01 | Kubernetes de referência | Não implantado | Substituir placeholders de registry/domínio, storage, secrets, probes e políticas. |
| K8S-02 | TLS Ingress/HPA | Incompleto | Configurar controller/certificados/metrics-server e validar em cluster real. |
| K8S-03 | Observabilidade equivalente no Kubernetes | Ausente | Manifests não contemplam a stack Compose completa. |
| CI-01 | Pipeline de testes | Implementada / verificar estado | Não assumir sucesso/falha atual de todo o workflow sem inspecionar os runs do SHA. |
| CI-02 | Dependências e builds Expo | Verificação pendente | Reexecutar auditoria de dependências, bundle Android/Web e testes de componentes no commit atual. |
| CI-03 | E2E de navegador | Incompleto | Cobrir jornadas humanas, não apenas HTTP 200 e testes estáticos. |
| CI-04 | E2E mobile/NFC | Não validado | Prova em dispositivo físico e condições reais de rede. |
| CI-05 | Concorrência/caos/restore | Não validado integralmente | Testes isolados de crash, consistência e recuperação, com evidência por SHA. |
| CI-06 | Critério integrado de conclusão | Pendente | Guardar SHA, ambiente, data, resultados PASS/FAIL/SKIP e limitações; SKIP não é PASS. |

**Evidências:** `docs/instalacao/publicacao-web.md`; `apps/mobile/README.md`; `docs/arquitetura/kubernetes.md`; `.github/workflows/ci.yml`; `docs/qualidade/matriz-de-validacao.md`.

## 12. Priorização de trabalho

A ordem considera: (1) risco de perda/corrupção de dados, (2) bloqueio de jornadas essenciais do laboratório, (3) segurança e capacidade de verificar resultados, (4) dependências técnicas, (5) valor demonstrável para o portfólio. **Não iniciar funcionalidades de banco real; permanecer em dados e operações fictícios.**

### P0 — Estabilizar e provar a base (antes de novas features)

| Ordem | Pacote | Referências | Aceite |
|---:|---|---|---|
| 1 | **Reerguer a stack e estabelecer baseline verificável** | CI-01, CI-06, AUT-01, FIN-01, OBS-01 | Registro por SHA, todos os serviços essenciais saudáveis, TLS confiável, APIs e navegação testadas; falhas e SKIPs explicitados. |
| 2 | **Fechar CI e problemas de dependências** | CI-01, CI-02 | Workflow íntegro para o commit usado, com auditorias e bundles necessários executados sem supressão silenciosa de falhas. |
| 3 | **Executar E2E bancário com banco descartável** | AUT-02, FIN-01, FIN-02, FIN-03, FIN-07, CI-03 | Cadastro OTP, login, Pix, transferência, pagamento, extrato, comprovante, MFA, idempotência e autorizações comprovados. |
| 4 | **Integridade sob concorrência e falhas** | FIN-02, FIN-10, SCL-01, SCL-10, CI-05 | Não ocorre débito duplo nem estado parcial após retry, crash ou workers concorrentes. |
| 5 | **Proteção e restauração dos dados** | DR-01 a DR-08 | Pelo menos uma restauração isolada íntegra demonstrada e estratégia de backup/segredos documentada. |
| 6 | **Corrigir discrepâncias visíveis de dados** | AUT-12, AUT-13, WEB-03, WEB-04 | Perfil e dashboard exibem dados contratuais verdadeiros, sem placeholders incorretos. |

### P1 — Fechar experiências de cliente e mobile

| Ordem | Pacote | Referências | Aceite |
|---:|---|---|---|
| 7 | **Recuperação segura de conta e MFA** | AUT-05, AUT-09 | Recuperação com validação de identidade, expiração e revogação de sessões comprovadas. |
| 8 | **Notificações/eventos do banco** | WEB-01, WEB-02, OBS-11 | Alertas reais de eventos fictícios, preferências respeitadas e canal externo de laboratório testado. |
| 9 | **Pagamento demonstrativo e comprovantes aprimorados** | FIN-08, FIN-17 | UX sem sugerir consulta real de boleto; validação clara, recibo/exportação e erros coerentes. |
| 10 | **Mobile instalável e NFC real testado** | MOB-02 a MOB-09 | Development Build funcionando, API HTTPS, uso offline/intermitente e NFC E2E em hardware próprio. |
| 11 | **Pix QR/copia e cola e extrato mais útil** | FIN-04, FIN-05, FIN-11 | Fluxos inteiramente fictícios testados, sem duplicidades e com contratos claros. |
| 12 | **Uniformização da UX web/mobile** | WEB-05 a WEB-10, MOB-07, MOB-12 | Navegação e estados consistentes, acessibilidade e testes reais automatizados. |

### P2 — Observabilidade e resiliência operacional

| Ordem | Pacote | Referências | Aceite |
|---:|---|---|---|
| 13 | **Confiabilidade de observabilidade** | OBS-01 a OBS-11, OBS-16 | Targets por réplica, dashboards com dados, Zabbix validado, alertas entregues e expiracão TLS monitorada. |
| 14 | **Segurança de borda e gerência** | ADM-03 a ADM-05, SEC-02 a SEC-05 | Controle de funcionários, cabeçalhos, auditoria e acesso remoto revisados. |
| 15 | **Failover e autoscaling seguros** | SCL-03 a SCL-09, SCL-14 | Testes de falha com recuperação, decisão de escala observável e estado declarativo consistente. |
| 16 | **Publicação remota isolada** | PUB-02 a PUB-05 | Demo separada, autenticação na borda, acesso negado/autorizado, TLS e rollback testados. |

### P3 — Pesquisa e evolução avançada

| Ordem | Pacote | Referências | Aceite |
|---:|---|---|---|
| 17 | **PQC ampliada** | PQC-03 a PQC-12 | Gestão de chaves, mTLS, provas por commit e telemetria com desenho validado; sem afirmação de PQC universal. |
| 18 | **Kubernetes completo** | K8S-01 a K8S-03 | Cluster de laboratório realmente implantado, com observabilidade, segurança e persistência comparáveis ao Compose. |
| 19 | **MITRE e tracing distribuído** | OBS-12 a OBS-15 | Integração segura, correlação temporal verificável e rastreabilidade sem alegar detecção não comprovada. |
| 20 | **HA multi-host e recursos bancários opcionais** | SCL-04 a SCL-06, FIN-09, FIN-12 a FIN-16 | Benefício demonstrado e escopo decidido; não sacrificar integridade/segurança por amplitude. |

## 13. Itens que **não** devem voltar ao backlog como “ausentes”

- **Zabbix `host.update`:** a `main` atual já preserva interfaces no update; falta confirmar funcionamento, não escrever novamente a correção.
- **Cadastro por e-mail:** endpoints `signup/start`, `signup/resend` e `signup/verify` existem; a dependência SMTP e a UX precisam de fechamento.
- **Agendamentos:** worker, reserva de saldo e `SKIP LOCKED` existem; falta robustez comprovada, não uma implementação do zero.
- **PQC:** código de ML-DSA e handshake híbrido existe; permanece experimental e não cobre todas as camadas.
- **NFC:** há leitura/gravação NDEF em código; falta validação no aparelho e não há EMV.
- **Escala:** réplicas e controlador supervisionado existem; o ausente é HA/scale-in/orquestração completa.
- **Vitrine pública:** modo opcional já existe; não confundir com demo bancária interativa pública.

## P0-01 — Registro de execução (23/11/2026)

**Estado: automação preparada; validação da instalação Kali ainda não comprovada.**

- O validador `scripts/validate-cjbank-total.sh` foi corrigido para identificar automaticamente o nome efetivo do projeto Docker Compose, em vez de assumir `cj-project-main-local`.
- O novo `scripts/validate-cjbank-baseline.sh` implementa `--start` (reconstrução supervisionada por scripts oficiais), `--deep` (testes de backend isolados) e modo padrão de auditoria somente leitura.
- Cada execução local registra SHA, branch, alterações locais, resumo PASS/FAIL/WARN/SKIP e evidências sob diretório privado fora do checkout.
- A sessão de análise no GitHub **não dispõe de acesso ao Docker ou à CA do computador Kali**. Portanto, **nenhum PASS de runtime foi atribuído**. O estado só muda para concluído quando houver resultado real e análise dos WARN/SKIP.

Comando de aceite no Kali, depois de configurar `infra/.env` e atualizar o clone:

```bash
bash scripts/validate-cjbank-baseline.sh --start
```

O `--start` executa o inicializador HTTPS e pode alterar hosts/CA/URLs, construir containers e aplicar migração aditiva; não apaga volumes. Se a stack já estiver rodando, use `bash scripts/validate-cjbank-baseline.sh` sem flags.

**Artefatos:** [Script P0-01](../../scripts/validate-cjbank-baseline.sh) · [Manual de scripts](../../scripts/README.md).

### Evidência adicional: Loki (23/11/2026)

A primeira execução da P0-01 registrou **PASS 83 / FAIL 1 / WARN 1 / SKIP 2**. O único FAIL foi a sondagem `http://127.0.0.1:3100/ready` do Loki. O WARN era working tree modificada; os SKIPs foram Ruff indisponível e suite backend isolada não solicitada.

Posteriormente, o operador forneceu diagnóstico de execução local mostrando `cj-project-loki-1`, `cj-project-alloy-1` e `cj-project-grafana-1` em execução. A requisição `/ready` retornou **HTTP 200 OK em 23/11/2026, 22:28:49 UTC**, e os logs do Loki exibidos naquele intervalo continham checkpoints e sincronização de tabelas, sem erro persistente identificado. Os logs do Alloy mostram inicialização e leitura de arquivos de logs Docker.

**Interpretação:** falha anterior não se reproduziu nessa amostra. Causa raiz **não confirmada**; não declarar correção definitiva nem ingestão LogQL validada sem nova evidência. **Próximos aceites:** repetir `bash scripts/validate-cjbank-baseline.sh` sem `--start`; confirmar zero FAIL; executar consulta LogQL de eventos recentes; revisar WARN/SKIP. Não descartar volume `loki_data`.

## 14. Links de referência

- [Backlog e prioridades histórico](melhorias-planejadas.md)
- [Contratos de serviços](../aplicacao/contratos-de-servicos.md)
- [Telas e contratos do frontend](../../apps/frontend/PAGINAS_E_CONTRATOS.md)
- [App mobile e requisitos de NFC/WAN](../../apps/mobile/README.md)
- [Console gerencial](../aplicacao/console-gerencial.md)
- [PQC experimental](../seguranca/criptografia-pos-quantica.md)
- [Escalabilidade fase 2](../escalabilidade/evolucao.md)
- [Alta disponibilidade](alta-disponibilidade.md)
- [Observabilidade](../observabilidade/README.md)
- [MITRE](../../monitoring/mitre/README.md)
- [Backup/restauração](../runbooks/BACKUP_RESTAURACAO.md)
- [CI](../../.github/workflows/ci.yml)

**Regra de atualização:** cada item só deve mudar para “concluído” com código, testes, evidência de execução, SHA e atualização deste inventário. Não tratar documentação, JSON de dashboard, HTTP 200 em healthcheck ou teste SKIP como prova isolada de funcionalidade completa.
