# Segurança — Banco Aurora (laboratório)

Esta página separa controles implementados de hardening pendente. O projeto é acadêmico, não é sistema bancário de produção e não comprova conformidade regulatória.

## Controles implementados

- Seeds sintéticos; não usar CPF, contato, credenciais ou dinheiro reais.
- Segredos em infra/.env, ignorado pelo Git. JWT_SECRET precisa ter pelo menos 32 caracteres aleatórios.
- PostgreSQL separa POSTGRES_USER (admin/bootstrap) de bank_app (runtime). zbx_monitor recebe pg_monitor para monitoramento.
- Portas do host em 127.0.0.1; frontend, APIs e gateways não publicam portas próprias.
- Seis redes Docker segregam entrada, clientes, plano transacional, dados, observabilidade e control plane Zabbix.
- Firewall permite GET, HEAD, POST, PUT, DELETE e OPTIONS; TRACE, PATCH, CONNECT e outros métodos são rejeitados. Corpo 100 KiB; auth 5 req/s/IP burst 10; outras APIs 30 req/s/IP burst 60; 40 conexões/IP.
- Firewall/gateway bloqueiam métricas públicas, docs OpenAPI e arquivos sensíveis. Access logs evitam query string e normalizam lookup para reduzir exposição de identificadores Pix.
- Senhas locais bcrypt; JWT HS256; OAuth Google valida state/cookie/ID token quando configurado.
- SQL parametrizado, locks determinísticos, transações e Idempotency-Key.
- Contas bloqueadas não enviam nem recebem; extrato/comprovante filtrados pelo titular.
- Segredo TOTP cifrado e step usado persistido para impedir reutilização do mesmo intervalo.
- Verificação telefônica com desafio expirável/HMAC e limites, quando provedor configurado.

## Configuração segura

1. Copie infra/.env.example para infra/.env e gere cada segredo com openssl rand -hex 32.
2. Configure chmod 600 infra/.env e nunca publique o arquivo.
3. Mantenha MFA_ENCRYPTION_KEY estável e independente de JWT_SECRET.
4. Use quatro valores distintos para os segredos ZABBIX_*.
5. Para SMS, use endpoint confiável/token dedicado; não registre códigos em logs.
6. Use banco temporário para integração; não execute testes destrutivos em banco real.

## MFA e telefone

POST /api/accounts/security/mfa/setup gera segredo/URI otpauth; /enable confirma TOTP; operações suportadas aceitam X-Transaction-TOTP. Telefone só vira chave Pix após cadastro E.164 e confirmação SMS. Sem SMS_PROVIDER_URL/TOKEN, o envio retorna 503.

## Riscos abertos

- **MFA ativo pode ser substituído pelo endpoint de habilitação:** o handler aceita segredo novo e TOTP correspondente e atualiza a linha com upsert; não exige fator antigo/reautenticação forte quando já há MFA ativo. Corrigir antes de uso real.
- Mudança de senha não revoga automaticamente sessões existentes.
- Flags de alertas são persistidas, mas não há pipeline de envio real de alertas por e-mail/SMS. SMS implementado é verificação de telefone.
- Backend não tem rate limit distribuído por usuário/conta. Firewall limita por IP, sem eliminar credential stuffing distribuído.
- JWT HS256 usa segredo compartilhado; rotação formal/gestão de identidade de produção não estão implementadas.
- HTTP sem TLS no Compose local; não expor na Internet sem TLS, domínio, proxy confiável, firewall de host, políticas de rede e gestão de segredos.
- PostgreSQL é instância única sem failover; gateway standby é manual.
- Autoscaler com Docker socket dá privilégio elevado; permanece opt-in.
- Não há pentest, scanner abrangente de dependências, browser E2E completo ou certificação.
- Kubernetes é base de migração, requer TLS, NetworkPolicies, segredos, storage e validação real.
- Pix/pagamentos/transferências são simulações.

## Testes de segurança sugeridos

Execute no laboratório e com dados sintéticos: rate limit e TRACE; PUT/DELETE alcançam autenticação (401 sem JWT); isolamento por titular; idempotência/concorrência em PostgreSQL temporário; revogação de sessão; hardening do ciclo MFA.

Comandos: scripts/test-firewall.sh, scripts/test-network.sh, scripts/validate-extreme.sh.