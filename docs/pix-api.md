# API Pix — Banco Aurora

Todas as rotas exigem `Authorization: Bearer <JWT>`. A API fica no `accounts-api` porque esse serviço é dono de `pix_keys` e do ledger; não existe um segundo serviço/ledger duplicado.

| Método e rota | Uso |
|---|---|
| `GET /api/pix/keys` | Lista apenas as chaves da conta autenticada. |
| `POST /api/pix/keys` com `{"keyType":"cpf"}` | Registra o CPF cadastrado; se a chave já existir, devolve a atual. |
| `POST /api/pix/keys` com `{"keyType":"email"}` | Registra apenas e-mail com `email_verified=true` pelo Google. Sem e-mail verificado responde 400. |
| `POST /api/pix/keys` com `{"keyType":"random"}` | Gera uma chave aleatória no servidor. O cliente nunca escolhe a chave. |
| `DELETE /api/pix/keys/{id}` | Exclui somente chave da própria conta; chave alheia retorna 404. |
| `POST /api/pix/transfers` com `{"pixKey":"...","amountCents":100}` | Transfere para chave existente usando o mesmo ledger e `Idempotency-Key`. |

CPF é armazenado de forma canônica (11 dígitos) e aceito com ou sem máscara na entrada. A criação de chave é autenticada e bloqueada para conta inativa. Criar CPF/e-mail novamente devolve a chave existente; chaves aleatórias podem ser múltiplas.

Este é um laboratório fictício: não há integração com SPI/DICT do Banco Central, nem movimentação de dinheiro real.
