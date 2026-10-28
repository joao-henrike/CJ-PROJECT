# API Pix — Banco Aurora

Pix é uma simulação local no accounts-api, fonte única das chaves e do ledger. Não existe comunicação com SPI/DICT do Banco Central nem liquidação de dinheiro real.

## Autenticação e roteamento

Todas as rotas exigem Authorization: Bearer <JWT>. O caminho canônico é /api/pix/*; o gateway reescreve /api/pix/... para /pix/... no accounts-api. A UI também usa /api/accounts/pix/*, que chega aos mesmos handlers pelo prefixo da API de contas.

## Contratos

| Método/rota | Entrada | Comportamento |
|---|---|---|
| GET /api/pix/keys | JWT | Lista chaves do titular |
| POST /api/pix/keys | {"keyType":"cpf"} | CPF cadastrado e normalizado |
| POST /api/pix/keys | {"keyType":"email"} | E-mail Google somente se email_verified=true |
| POST /api/pix/keys | {"keyType":"random"} | Gera a chave no servidor |
| POST /api/pix/keys | {"keyType":"phone"} | Telefone E.164 verificado por SMS |
| DELETE /api/pix/keys/{key_id} | JWT | Remove chave da própria conta |
| POST /api/pix/transfers | {"pixKey":"valor","amountCents":100} | Transfere pela chave usando ledger existente |

Chave nova só é criada para conta ativa. Chaves CPF/e-mail/telefone são reaproveitadas se corresponderem ao valor atual; chaves aleatórias podem ser múltiplas. E-mail exige email_verified=true confirmado pelo Google. Telefone exige E.164, provedor e confirmação.

Transferência aceita Idempotency-Key. 100 centavos significa R$ 1,00 fictício. A chave precisa estar cadastrada e resolvida para uma conta. Saldo, bloqueio, locks e registro usam o ledger existente; não há ledger Pix separado.

## Verificação telefônica

POST /api/accounts/security/phone/send-code usa SMS_PROVIDER_URL e SMS_PROVIDER_TOKEN para enviar POST com Authorization: Bearer e JSON com to/message. O desafio expira em cinco minutos; há limites de envio/tentativas. Sem provedor, a rota retorna 503. Esse provedor serve à verificação; não implica alertas de transferência/login por SMS.

## Erros

- 400: payload inválido, tipo de chave incorreto ou falta de CPF/e-mail/telefone verificado.
- 401: JWT ausente/inválido.
- 403: conta bloqueada/operação proibida.
- 404: chave/conta não encontrada ou recurso de outro titular.
- 409: conflito de unicidade/idempotência.
- 422: saldo disponível insuficiente.
- 5xx: serviço/banco/provedor indisponível.

Gerenciamento de chaves é backend-only; pix.html executa transferência.