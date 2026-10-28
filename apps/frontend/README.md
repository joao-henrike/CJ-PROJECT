# Frontend — Banco Aurora

O frontend usado pelo Docker Compose fica em apps/frontend. É um servidor Node.js 24/Express que entrega HTML, CSS, JavaScript e a marca na mesma origem do gateway. Regras de saldo/ledger ficam nas APIs FastAPI.

apps/portal também existe no repositório, mas não é referenciado pelo Compose principal; apps/frontend é a fonte de verdade.

## Telas

| URL | Conteúdo |
|---|---|
| / | Landing page |
| /app.html | Ponte de navegação/retorno OAuth |
| /login.html | Login |
| /cadastro.html | Cadastro |
| /dashboard.html | Dashboard |
| /conta.html | Conta, extrato e comprovantes |
| /transferencias.html | Transferências imediatas/agendadas |
| /pagamentos.html | Pagamentos fictícios |
| /pix.html | Transferência Pix simulada |
| /perfil.html | Perfil e segurança |

As oito telas originais da branch Tiago têm CSS e JavaScript próprios; assets/images/logo.png é a marca. A CI compara hashes de oito HTML, oito CSS e logo com os originais, e verifica contratos dos JavaScripts.

## Funcionalidades conectadas

- Login/cadastro local, dashboard, conta, saldo, perfil, extrato paginado e comprovantes.
- Consulta de destinatário e transferência imediata.
- Transferências agendadas: a API reserva saldo, worker accounts-api processa vencimentos, perfil lista/cancela pendências.
- Pagamento fictício via payments-service para BILLERS-0; sem integração bancária/código de barras real.
- Transferência Pix simulada no ledger local.
- Perfil/segurança: contato, flags persistidas, MFA TOTP transacional, histórico de acesso, sessões revogáveis e saldo total/bloqueado/disponível.
- Troca de senha local via PUT /api/auth/password; contas Google não têm senha local.

## Endpoints usados pela UI

| Função | Endpoint |
|---|---|
| Login/cadastro | POST /api/auth/login, POST /api/auth/signup |
| Perfil/saldo | GET /api/accounts/me, GET /api/accounts/balance/me |
| Extrato/comprovante | GET /api/accounts/transactions, GET /api/accounts/transactions/{id} |
| Destinatário/transferência | GET /api/accounts/lookup/{identifier}, POST /api/accounts/transfers |
| Pagamento | POST /api/payments/create |
| Pix | GET/POST /api/pix/keys, DELETE /api/pix/keys/{id}, POST /api/pix/transfers |
| Contato/preferências | GET/PUT /api/accounts/security/settings |
| Verificação telefone | POST /api/accounts/security/phone/send-code, POST /api/accounts/security/phone/verify |
| MFA | GET /api/accounts/security/mfa, POST /api/accounts/security/mfa/setup, POST /api/accounts/security/mfa/enable, DELETE /api/accounts/security/mfa |
| Sessões/histórico | GET /api/accounts/security/sessions, DELETE /api/accounts/security/sessions/{session_id}, GET /api/accounts/security/access-history |
| Agendamentos | POST/GET /api/accounts/scheduled-transfers, DELETE /api/accounts/scheduled-transfers/{transfer_id} |
| Senha local | PUT /api/auth/password |

A UI Pix também usa /api/accounts/pix/* como alias para handlers /pix/* em accounts-api. Quando MFA está habilitado, TOTP é enviado por X-Transaction-TOTP conforme pedido pela API.

## Limites e dependências externas

- Contas, saldos e transações são fictícios; não existe ligação ao SPI/DICT.
- Chaves Pix: CPF, e-mail Google verificado, aleatória e telefone verificado. Telefone depende de SMS_PROVIDER_URL/TOKEN; sem eles, envio de código retorna 503.
- Preferências emailNotifications, smsNotifications, loginAlerts e transferAlerts são armazenadas, mas não existe envio automático desses alertas. SMS é usado para verificação telefônica.
- O MFA precisa de hardening antes de uso real: o endpoint de habilitação pode substituir segredo ativo sem fator antigo/forte reautenticação.
- Trocar senha não revoga todas as sessões automaticamente. Apagar token em sessionStorage não equivale a revogação no servidor.

## Testes

scripts/test-frontend-integration.cjs verifica hashes originais, referências CSS/JavaScript/logo e tokens de contratos dos JavaScripts.

~~~bash
docker run --rm --network none \
  -v "$PWD:/workspace:ro" -w /workspace \
  node:24.21.0-alpine3.24 \
  node scripts/test-frontend-integration.cjs
~~~

A CI verifica sintaxe JavaScript, serve as oito páginas/assets pela borda e roda os testes backend em PostgreSQL temporário.

## Execução

~~~bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build frontend gateway gateway-standby firewall auth-service accounts-api payments-service
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps
~~~

Acesso: http://127.0.0.1:8080. Seeds cliente1 a cliente5 / teste123 são somente para laboratório.