# CJ-PROJECT — cadastro local com OTP por e-mail e telefone validado

> **MVP na branch `main` (16/11/2026):** cadastro local exige confirmação de um código de seis dígitos enviado por SMTP antes de criar `customers`, `users`, `accounts` ou emitir JWT. A conta Google continua usando ID token verificado pelo provedor. **Não é serviço bancário real**. Sem credenciais SMTP válidas, o cadastro por e-mail retorna **503** e não cria uma conta sem prova de posse.

## 1. Fluxo da aplicação

```text
cadastro.html + cadastro.js
    1. CPF/nome/email obrigatório + celular opcional
    2. senha e confirmação
    3. POST /api/auth/signup/start
          -> valida CPF/email/telefone/senha
          -> checa duplicações em MariaDB
          -> gera bcrypt da senha e código de 6 dígitos
          -> armazena HMAC-SHA256 do código em email_signup_challenges
          -> envia e-mail SMTP com TLS
          <- 202 { challengeId, expiresInSeconds:600, resendAfterSeconds:60 }
    4. pessoa insere código recebido
    5. POST /api/auth/signup/verify
          -> row lock + código/expiração/tentativas
          -> transaction MariaDB com dados de cliente/usuário/conta
          -> email_verified = true
          -> sessão JWT + registro de acesso
          <- 201 { token, customer, account }
    6. redireciona para dashboard
```

**Não há token nem conta antes da confirmação.** A rota legada `POST /api/auth/signup` retorna **409** no Compose principal e não permite contornar o OTP. Para manter os testes históricos, a suíte de integração isolada usa `email_signup_required=False` explicitamente; isso não é aplicado ao runtime principal.

## 2. APIs e contratos

| Método | Endpoint HTTP externo | Corpo JSON | Resposta |
| --- | --- | --- | --- |
| POST | `/api/auth/signup/start` | `fullName`, `username`, `password`, `documentId` (CPF opcional na API), **`email` obrigatório**, `phone` opcional | **202**, `challengeId`, TTL 600 s |
| POST | `/api/auth/signup/verify` | `challengeId` e `code` (seis dígitos) | **201**, JWT e conta, após validar |
| POST | `/api/auth/signup/resend` | `challengeId` | **200** após reenvio; **429** se menos de 60 s |
| POST | `/api/auth/signup` (legado) | Corpo legado | **409** no Compose principal |
| POST | `/api/auth/login` | `username`, `password` | 200 para contas existentes e verificadas via OTP ou Google; usuários de seed antigos mantidos |

Mensagens comuns: 400 (email/formato/código), 409 (dados já utilizados ou fluxo legado), 429 (cooldown), 503 (SMTP ausente/falha). Não publique JSON de sucesso contendo JWT. Código OTP fica apenas em mensagem de e-mail, **nunca retornado pela API**.

## 3. Proteções de segurança no código

- Código aleatório de **6 dígitos**, gerado com `secrets.randbelow`, verificado com `hmac.compare_digest`.
- Hash do código com **HMAC-SHA256** e chave derivada da `JWT_SECRET` estável; nunca guarda o OTP em claro.
- Desafio com ID aleatório `secrets.token_urlsafe(24)`; expira em **10 minutos**; **5 erros** bloqueiam a confirmação; reenvio tem intervalo **60 s**.
- O bcrypt é calculado antes de armazenar o cadastro pendente, portanto a tabela guarda **password_hash**, não a senha em texto.
- O banco utiliza `SELECT ... FOR UPDATE` para serializar a confirmação concorrente e impedir replay do desafio. A criação de conta continua transacional.
- `email_signup_challenges` tem unicidades temporárias para e-mail, username e documento; challenges expirados são limpos em novo pedido. Não há purge/cron periódico comprovado.
- Logs estruturados registram eventos/estado e classe de erro, **sem endereço de destino, corpo da mensagem, código, senha, CPF ou JWT**.
- SMTP usa `ssl.create_default_context`; **STARTTLS ou SSL implícito são exigidos**, sem fallback plaintext.
- O telefone é normalizado sintaticamente para E.164 (`+5511999998888`) e fica em `customers.phone_e164` com `phone_verified = FALSE`. **Não** implica posse comprovada do número.

**Limitações:** um OTP por e-mail valida posse do endereço no momento do cadastro, não é MFA de alto nível para operações transacionais; RFC de e-mail, reputação de remetente, entrega e anti-fraude exigem serviços externos. Rate limits globais da borda ajudam, mas quotas por IP/destinatário e bloqueio de abuso podem precisar de evolução para uso público.

## 4. Configurar SMTP real em infra/.env

Copie todo o modelo para nova instalação, sem sobrescrever `.env` existente. **Não cole senhas na documentação, chat ou GitHub**.

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || { echo "Copie infra/.env.example e configure segredos primeiro"; exit 1; }
chmod 600 infra/.env
nano infra/.env
```

Ajuste as **seis variáveis**:

| Variável | O que preencher |
| --- | --- |
| `SMTP_HOST` | Host SMTP de seu provedor (por exemplo, provedor de e-mail transacional) |
| `SMTP_PORT` | 587 para STARTTLS; 465 para TLS implícito |
| `SMTP_USERNAME` | Usuário/API login SMTP quando exigido |
| `SMTP_PASSWORD` | Senha específica do SMTP, token de API SMTP ou app password |
| `SMTP_FROM_EMAIL` | Endereço de remetente **verificado no provedor** |
| `SMTP_SECURITY` | `starttls` ou `ssl`; nunca `none` |

Você precisa de uma conta SMTP **sob seu controle** e credenciais reais. Para boa entregabilidade, configurar domínio/remetente com SPF, DKIM e DMARC no provedor quando aplicável. **Sem SMTP configurado, o backend deve recusar cadastro e nunca liberar token antes da verificação.**

## 5. Migração e reinicialização no Kali com dados persistentes

Ao executar `bash scripts/up-cjbank-local.sh` **após git pull**, o `scripts/up-https.sh` executa automaticamente a migração aditiva `scripts/migrate-email-signup.sh` após subir a stack. A migração cria a tabela `email_signup_challenges` se ausente e adiciona as colunas/índice de verificação de e-mail ausentes em volumes antigos; não exclui clientes, contas, transações, backups ou volumes.

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
git status -sb
git pull --ff-only origin main || exit 1
# Edite SMTP no .env sem regenerar senhas do projeto
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml config --quiet || exit 1
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh
```

Se quiser validar a tabela isoladamente depois do start, sem imprimir dados:

```bash
bash scripts/migrate-email-signup.sh
```

O script acima faz SQL DDL idempotente (mudança de esquema); execute somente em ambiente autorizado após revisar o arquivo SQL. Ele usa o root **dentro do container** e não exibe senhas em argumentos.

## 6. Testes sem enviar e-mails reais

- `apps/backend/auth-service/tests/unit/test_email_verification.py`: formato de e-mail, E.164, OTP expirado, cinco erros, resend e SMTP indisponível, sem rede.
- `apps/backend/auth-service/tests/integration/test_email_signup.py`: banco MariaDB efêmero; `CaptureSMTP` registra códigos **apenas na memória do processo de teste**, não envia mensagens externas.
- `scripts/test-frontend-integration.cjs`: contrato do frontend `/signup/start`, `/signup/verify`, `/signup/resend` e inputs da terceira etapa.
- CI: [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) executa testes de backend com DB temporário; status real precisa ser confirmado pelo commit.

**Teste de e-mail real:** configure um SMTP seu e use uma conta e inbox de teste autorizadas. Insira o código manualmente na tela `cadastro.html`; confira 202 → 201 e login. Sem endpoint SMTP real ou usuário com inbox, **não há como garantir entrega efetiva ao destinatário**.

## 7. SMS: é viável?

**Sim, como etapa opcional futura**, mas não é necessário para a primeira versão. Seria preciso provedor/API de SMS transacional (ex.: AWS End User Messaging ou Twilio Verify), saldo/quotas, cobertura brasileira, controles de anti-fraude e registro dos custos por tentativa. A cobrança pode ocorrer por mensagem mesmo que o usuário não complete o cadastro; verifique tarifas atualizadas antes de contratar.

O serviço já tinha tabela `phone_verification_challenges` e integrações SMS opcionais em `accounts-api`, mas o Compose base **não encaminha** `SMS_PROVIDER_URL` e `SMS_PROVIDER_TOKEN`; não declarar SMS ativo apenas por existirem funções.

Conforme o [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html), SMS/PSTN é um autenticador **restrito** devido a portabilidade de número, SIM swap e riscos de interceptação; deve existir outra alternativa de autenticação. Para autenticação forte de transferências, preferir passkeys/WebAuthn ou TOTP já previsto no projeto. E-mail OTP aqui é **verificação de endereço**, não segundo fator para pagamentos.

Links: [Backend Auth](../../apps/backend/auth-service/README.md), [Frontend](../../apps/frontend/PAGINAS_E_CONTRATOS.md), [Banco MariaDB](../../db/mariadb/README.md), [Runbooks](../runbooks/README.md).

## Diagnóstico SMTP por réplica

Depois de configurar o provedor e recriar o auth-service, execute `bash scripts/check-email-smtp.sh`. Todas as réplicas em execução testam configuração, conexão TLS, autenticação SMTP (quando configurada) e NOOP. Para um teste real de entrega, use `bash scripts/check-email-smtp.sh seu-email-de-teste@example.com` com uma caixa sob seu controle. Apenas a primeira réplica tenta enviar uma mensagem de diagnóstico sem OTP. O aceite SMTP não garante chegada à caixa de entrada; confira também o spam. Não são exibidos segredos nem códigos. A migração de cadastro agora adiciona colunas/índice ausentes em volumes antigos; a confirmação usa uma única transação para provisionar e consumir o challenge, e falhas de reenvio preservam o código anterior.

### Gmail SMTP

Para `smtp.gmail.com`, o backend negocia TLS e utiliza explicitamente `AUTH LOGIN` sem resposta inicial, em vez da selecao automatica de mecanismos de `smtplib.login()`. Outros provedores preservam a negociacao anterior. A porta 465 com `SMTP_SECURITY=ssl` e a conta que gerou a senha de aplicativo devem corresponder ao teste local autorizado. O diagnostico informa o codigo numerico de rejeicao sem imprimir a resposta bruta nem credenciais.
