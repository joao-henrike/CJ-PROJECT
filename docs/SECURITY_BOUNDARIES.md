# CJ Bank — fronteiras de confiança e modelo de segurança

> Análise do **laboratório**, não atestado de pentest ou conformidade financeira. Bases: `infra/docker-compose.yml`, `apps/firewall/nginx.conf`, `apps/gateway/nginx.conf`, `security/README.md` e código FastAPI.

## Fronteiras

| Fronteira | Controle presente | Garantia que não deve ser inferida |
| --- | --- | --- |
| Host → aplicação | bind padrão em `127.0.0.1:8080`; firewall Nginx HTTP | TLS, autenticação de borda, exposição segura à Internet |
| Firewall → gateway | somente `edge_net`, gateways sem host port | failover automático do gateway |
| Gateway → APIs | `bank_net` e reescrita explícita de rotas | criptografia mTLS interna ou isolamento por identidade |
| APIs → dados | `data_net internal`; MariaDB acessível via `bank_app` | contenção de todas as possibilidades de movimento lateral |
| Zabbix → MariaDB | `zabbix-agent2` dual-homed com `zbx_monitor` | acesso direto do Zabbix Server ao MariaDB |
| Logs | Alloy via Docker socket, Loki com retenção local | armazenamento de auditoria imutável |
| Escala | autoscaler opcional com Docker socket | isolamento de privilégios do daemon |
| Mobile | NFC NDEF e autenticação no backend | EMV, transação adquirente ou proteção criptográfica da etiqueta |

## Identidade e autorização

- Auth-service usa hashes de senha BCrypt, validação OAuth Google opcional, JWT e sessões em `auth_sessions`.
- `require_user` valida JWT e consulta sessão ativa (revogação); contas são derivadas da identidade autenticada, reduzindo risco de IDOR na origem.
- Fluxos transacionais podem exigir TOTP por cabeçalho `X-Transaction-TOTP` quando MFA está habilitado.
- Segredos TOTP cifrados por chave derivada de `MFA_ENCRYPTION_KEY` ou fallback a `JWT_SECRET`. A chave **deve permanecer estável**, separada e protegida.
- `phone_verification_challenges` contém HMAC do código, janela temporal e limitação de tentativas; envio real depende de `SMS_PROVIDER_URL/TOKEN`.
- Registros financeiros são inteiros em centavos, transferências são transacionais e `Idempotency-Key` reduz duplicação em retries. Verifique comportamento de operações concorrentes no banco para além dos unit tests.

## Firewall e roteamento

`apps/firewall/nginx.conf`: métodos GET/HEAD/POST/PUT/DELETE/OPTIONS, `client_max_body_size 100k`, proteção por IP (5 req/s auth; 30 req/s demais APIs), limite de conexões, cabeçalhos de segurança, CORS apenas Expo Web local e ocultação pública de `/metrics`, `/docs`, `/openapi.json`, `.env` e artefatos sensíveis. O rate limit não substitui antiabuso distribuído. Configure corretamente proxies confiáveis se usar reverse proxy adicional; `X-Forwarded-For` arbitrário não pode virar identidade de cliente confiável.

## Controles de containers

O Compose define `security_opt: no-new-privileges:true`, `pids_limit`, CPU e memória por serviço e rotação de logs. Serviços selecionados usam `cap_drop: ALL`, `read_only` e `tmpfs`; nem todos podem abandonar capabilities porque dependem dos entrypoints oficiais. Não atribuir hardening uniforme onde ele não aparece no YAML.

Exposições especiais: `autoscaler` monta `/var/run/docker.sock` com poder efetivo de administração do host; `alloy` lê logs via socket; `node-exporter` e `cadvisor` acessam recursos do host. Audite permissões e mantenha perfis opcionais desativados na execução padrão.

## Segredos e dados

- Use `infra/.env.example` como **modelo**, nunca registre `infra/.env` no Git.
- Senhas administrativas MariaDB/Zabbix/Grafana são diferentes da senha de runtime `bank_app`. Usuário `zbx_monitor` tem apenas permissões de monitoramento necessárias; revisar concessões antes de produção.
- Não registre CPFs, telefones, chaves Pix, tokens ou códigos TOTP reais. O firewall mascara o segmento de lookup nos logs, mas revise logs de aplicação e métricas antes de alimentar com dados sensíveis.
- MariaDB tem bind localhost para debug na porta 3307; isso **não** é comunicação interna das APIs.
- MariaDB e Zabbix PostgreSQL não têm replicação/failover configurados. Retenção Loki de laboratório e rotação Docker não substituem backup/testes de recuperação.

## Principais riscos residuais / prioridades

1. CI recente falhou em testes, builds e auditoria de dependências: não declarar build atual como aprovado.
2. Scrape estático por serviço no Prometheus não garante visibilidade de cada réplica nem alerta de degradação parcial.
3. Liveness do payments-service não testa seu upstream.
4. Banco e firewall únicos: ausência de alta disponibilidade integral.
5. Acesso privilegiado ao Docker socket por componentes de observabilidade e escala.
6. Agendamentos iniciados nas réplicas Accounts API: validar sincronização entre workers.
7. Sem TLS interno/externo por padrão, sem WAF gerenciado, sem integração financeira real ou certificação regulatória.

## Verificação orientada ao laboratório

Confirme bindings com `docker compose ... ps`, regras públicas usando `scripts/test-firewall.sh`, isolamento com `scripts/test-network.sh`, transações e idempotência com testes backend e fluxo E2E no banco **temporário**, autenticação e sessões com os testes dedicados. Não utilize um ambiente com dados reais para sondagens destrutivas.

Veja [arquitetura](ARCHITECTURE_CURRENT.md), [operações](OPERATIONS_RUNBOOK.md) e [validação](VALIDATION_MATRIX.md).
