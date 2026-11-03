# API Pix — Banco Aurora

> **Documentação técnica consolidada (03/11/2026):** [índice atualizado, diagramas Draw.io, operação, serviços, segurança e validação](../docs/README.md). Este guia histórico/especializado permanece disponível e foi preservado.

Todas as rotas exigem `Authorization: Bearer <JWT>`. A API fica no `accounts-api` porque esse serviço é dono de `pix_keys` e do ledger; não existe um segundo serviço/ledger duplicado.

| Método e rota | Uso |
|---|---|
| `GET /api/pix/keys` | Lista apenas as chaves da conta autenticada. |
| `POST /api/pix/keys` com `{"keyType":"cpf"}` | Registra o CPF cadastrado; se a chave já existir, devolve a atual. |
| `POST /api/pix/keys` com `{"keyType":"email"}` | Registra apenas e-mail com `email_verified=true` pelo Google. Sem e-mail verificado responde 400. |
| `POST /api/pix/keys` com `{"keyType":"random"}` | Gera uma chave aleatória no servidor. O cliente nunca escolhe a chave. |
| `POST /api/pix/keys` com `{"keyType":"phone"}` | Registra o telefone E.164 da conta somente após verificação por OTP. |
| `DELETE /api/pix/keys/{id}` | Exclui somente chave da própria conta; chave alheia retorna 404. |
| `POST /api/pix/transfers` com `{"pixKey":"...","amountCents":100}` | Transfere para chave existente usando o mesmo ledger e `Idempotency-Key`. |

CPF é armazenado de forma canônica (11 dígitos) e aceito com ou sem máscara na entrada. A criação de chave é autenticada e bloqueada para conta inativa. Criar CPF/e-mail/telefone novamente devolve a chave existente; chaves aleatórias podem ser múltiplas. A chave por telefone exige `phone_verified=true` no MariaDB. Para enviar o código, configure `SMS_PROVIDER_URL` e `SMS_PROVIDER_TOKEN` em `infra/.env`; o endpoint envia um `POST` JSON `{"to":"+...","message":"..."}` com `Authorization: Bearer <token>`, limita envios a cinco por titular por hora e o código expira em cinco minutos. Sem provedor configurado, o backend retorna 503 em vez de simular envio.

Este é um laboratório fictício: não há integração com SPI/DICT do Banco Central, nem movimentação de dinheiro real.
