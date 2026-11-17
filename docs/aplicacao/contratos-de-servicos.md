# CJ Bank — catálogo técnico de serviços, APIs e dados

> Inventário do código existente, não especificação de integrações reais. **No modo HTTPS local validado (14/11/2026)** a entrada do navegador é `https://cjbank.com` → `tls-edge:443` → `firewall:8082` → gateway; `http://localhost:8080` refere-se ao **Compose base sem overlay HTTPS**. Os endpoints de API abaixo permanecem nos mesmos caminhos relativos; todos os dados bancários são simulados. Consulte [validações HTTPS](../HTTPS_LOCAL_CJBANK.md).

## Contrato da origem HTTPS e retorno de OAuth

O frontend executa requisições `fetch('/api/...')` na **mesma origem**, portanto recebe `https://cjbank.com/api/...` no modo local, evitando URLs HTTP fixas nas principais telas de login e dashboard. Não há alteração de prefixos do gateway ou de contrato HTTP das APIs. O script `up-cjbank-local.sh` define `PORTAL_BASE_URL=https://cjbank.com` e `GOOGLE_CALLBACK_URL=https://cjbank.com/api/auth/google/callback`, mas o Google OAuth depende de provedor, credenciais e regras de callback externas e **não foi homologado** nesse domínio local.

Verifique `curl --noproxy '*' -I https://cjbank.com` e endpoints `/api/auth/health`, `/api/accounts/health`, `/api/payments/health`; sucesso HTTP 200 foi observado no Debian, mas não equivale ao POST de login completo. Consulte [matriz](../VALIDATION_MATRIX.md).

## Roteamento efetivo

| Prefixo externo | Gateway | Responsável interno | Semântica |
| --- | --- | --- | --- |
| `/` | `frontend:3000` | Node/Express | HTML/CSS/JS estático |
| `/api/auth/*` | tira `/api/auth/` | FastAPI auth-service:3000 | login/cadastro/senha/Google |
| `/api/accounts/*` | tira `/api/accounts/` | FastAPI accounts-api:3000 | contas e demais recursos |
| `/api/pix/*` | transforma em `/pix/*` | **mesma accounts-api** | chaves e Pix simulado |
| `/api/payments/*` | tira `/api/payments/` | FastAPI payments-service:3000 | instruções de pagamento |
| Outros caminhos `/api/*` | regra de 404 | nenhum | não caem no frontend |

## Auth Service

Código: `apps/backend/auth-service/auth_service/{routes,services,repositories,main}.py`.

| Método | Rota externa | Ação |
| --- | --- | --- |
| GET | `/api/auth/health` | Readiness do serviço e conexão de banco |
| POST | `/api/auth/login` | Credenciais locais → JWT com sessão |
| POST | `/api/auth/signup` | Cria cliente, usuário, conta e chaves pertinentes transacionalmente |
| PUT | `/api/auth/password` | Alterar senha autenticada |
| GET | `/api/auth/google` | Iniciar OAuth quando configurado |
| GET | `/api/auth/google/callback` | Callback OAuth com state/cookie |

O JWT vincula o titular à sessão no banco e é validado para as operações protegidas. Google OAuth depende de credenciais e provedor externo; não está ativo por padrão quando ausentes as variáveis.

## Accounts API

Código: `apps/backend/accounts-api/accounts_api/{routes,banking_extras,services,repositories,pix,cards,main}.py`.

| Método | Rota externa | Ação |
| --- | --- | --- |
| GET | `/api/accounts/health` | Saúde e banco |
| GET | `/api/accounts/balance/me` | Saldo do titular |
| GET | `/api/accounts/me` | Perfil/conta autenticada |
| GET | `/api/accounts/transactions` | Extrato paginado/filtrado |
| GET | `/api/accounts/transactions/{id}` | Comprovante visível ao titular |
| GET | `/api/accounts/lookup/{identifier}` | Confirmação de conta/chave Pix com nome mascarado |
| POST | `/api/accounts/transfers` | Transferência interna atômica |
| GET/POST | `/api/pix/keys` | Listar/criar chaves |
| DELETE | `/api/pix/keys/{key_id}` | Excluir chave |
| POST | `/api/pix/transfers` | Transferir por chave Pix fictícia |
| GET/POST | `/api/accounts/cards` | Cartões virtuais demonstrativos |
| POST | `/api/accounts/cards/{card_id}/status` | Bloquear/desbloquear cartão de teste |
| POST | `/api/accounts/cards/payments` | Pagamento NFC/NDEF de laboratório |
| GET/PUT | `/api/accounts/security/settings` | Configurações e preferências |
| POST | `/api/accounts/security/phone/send-code` | Solicitar validação por SMS externo configurado |
| POST | `/api/accounts/security/phone/verify` | Verificar código |
| GET | `/api/accounts/security/mfa` | Estado MFA |
| POST | `/api/accounts/security/mfa/setup` | Preparar TOTP |
| POST | `/api/accounts/security/mfa/enable` | Ativar MFA |
| DELETE | `/api/accounts/security/mfa` | Desativar MFA |
| Várias | `/api/accounts/security/*` e agendamentos | Sessões, acessos e transferências agendadas: contrato exato em `banking_extras.py` |

A API não aceita um identificador arbitrário de conta de origem para operações protegidas: deriva a conta do titular autenticado. Sessões podem ser revogadas, e o token é revalidado perante `auth_sessions`.

## Payments Service

Código: `apps/backend/payments-service/payments_service/{routes,services}.py`.

- `GET /api/payments/health`: confirma apenas liveness local.
- `POST /api/payments/create`: recebe nome do recebedor/valor, repassa o JWT, chave `Idempotency-Key` e eventual `X-Transaction-TOTP` à Accounts API. A contraparte é a conta fictícia `BILLERS-0`.
- O serviço **não** conecta no MariaDB e **não** mantém ledger próprio. Erros do upstream são tratados pelo adaptador/serviço, não por compensação financeira local.

## Modelo de dados

**Único banco transacional:** MariaDB 11.4, esquema `db/mariadb/001_schema.sql`; valores monetários são inteiros em **centavos**, não float.

| Tabela | Propósito |
| --- | --- |
| `customers` | titulares |
| `users` | credenciais e provedor |
| `accounts` | saldo, saldo reservado, status |
| `transactions` | ledger, status, tipo, chave de idempotência |
| `pix_keys` | chaves Pix simuladas |
| `payment_cards` | cartões virtuais de laboratório |
| `account_preferences` | preferências/notificações |
| `account_security_settings` | MFA TOTP e controles |
| `auth_sessions` | sessões e revogação |
| `auth_access_events` | histórico de autenticação |
| `phone_verification_challenges` | desafios de verificação de telefone |
| `scheduled_transfers` | reservas e agendamentos |

Invariantes relevantes no SQL: `transactions.amount_cents > 0`; unicidade da chave de idempotência por conta de origem; unicidade de `pix_keys.key_value`; check de saldo bloqueado entre zero e saldo. Contas são bloqueadas com `SELECT ... FOR UPDATE` no caminho de transferência e os dois saldos mudam dentro de uma transação SQL.

## Fluxos de negócio

1. **Login/cadastro:** cliente → firewall → gateway → auth-service → MariaDB → JWT/sessão.
2. **Transferência:** cliente com JWT (+ TOTP quando habilitado) → accounts-api → contas ordenadas e travadas → validações → débito/crédito e evento no ledger na mesma transação → comprovante.
3. **Pix simulado:** `/api/pix/*` → accounts-api → tabela `pix_keys` → mesma rotina de transferência; sem SPI/DICT.
4. **Pagamento:** cliente → payments-service → accounts-api com JWT e idempotência → mesma transação do ledger.
5. **NFC:** leitura de etiqueta NDEF no mobile nativo → confirmação → endpoint de cartões → ledger simulado. NDEF pode ser copiado/alterado; não equivale a pagamento por cartão.
6. **Agendamento:** `banking_extras.py` reserva saldo em `blocked_balance_cents` e usa worker assíncrono no processo da Accounts API para execução; a concorrência entre réplicas exige teste e inspeção específicos.

## Limites e fontes

Não há SPI/DICT, Pix bancário real, adquirência, integração EMV/contactless, garantia de entrega de SMS sem provedor, nem segundo sistema financeiro independente. Para exemplos exatos de payloads Pix veja [docs/pix-api.md](../pix-api.md). Para qualquer endpoint de segurança ou agendamento que mude, extraia primeiro a rota exata de `banking_extras.py` e atualize esta tabela.
