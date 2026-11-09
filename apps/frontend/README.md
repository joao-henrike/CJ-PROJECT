# Frontend — CJ Bank

> **Documentação técnica consolidada (03/11/2026):** [índice atualizado, diagramas Draw.io, operação, serviços, segurança e validação](../../docs/README.md). Este guia histórico/especializado permanece disponível e foi preservado.

O frontend principal é servido pelo Express em `apps/frontend`. A aplicação ativa fica em `apps/frontend/public` (não em `apps/portal`, que é legado e não integra o Compose principal). São oito telas bancárias e uma landing page. HTML e CSS foram atualizados mantendo os contratos de API e o logo.

## Evolução do frontend (KISS)

Em 03/11/2026 foram catalogadas 22 referências (8 web e 14 mobile) em `docs/FRONTEND_REDESIGN_REFERENCES.md`. Em 09/11/2026, o usuário autorizou corrigir as pendências da auditoria #42: identidade CJ Bank, rotas, navegação, MFA transacional, CSS e API compartilhados, estado vazio e testes sem hashes visuais. A landing page foi redesenhada em 09/11/2026 no arquivo `apps/frontend/public/index.html`: hero central, apresentação visual da marca, cards de funcionalidades, seções de segurança e observabilidade e acesso por `/app.html`/`/cadastro.html`. O layout foi alterado de uma página inteiramente escura e dividida em colunas para uma apresentação editorial centralizada com blocos claros, mantendo o banner CJ BANK de referência. A reformulação visual das oito telas bancárias internas não foi incluída nesta etapa e continua dependendo de validação no navegador.

## Telas originais e endereços

| URL | HTML/CSS/JS |
| --- | --- |
| `/login.html` | `login.html`, `assets/css/login.css`, `assets/js/login.js` |
| `/cadastro.html` | `cadastro.html`, `assets/css/cadastro.css`, `assets/js/cadastro.js` |
| `/dashboard.html` | `dashboard.html`, `assets/css/dashboard.css`, `assets/js/dashboard.js` |
| `/conta.html` | `conta.html`, `assets/css/conta.css`, `assets/js/conta.js` |
| `/transferencias.html` | `transferencias.html`, `assets/css/transferencias.css`, `assets/js/transferencias.js` |
| `/pagamentos.html` | `pagamentos.html`, `assets/css/pagamentos.css`, `assets/js/pagamentos.js` |
| `/pix.html` | `pix.html`, `assets/css/pix.css`, `assets/js/pix.js` |
| `/perfil.html` | `perfil.html`, `assets/css/perfil.css`, `assets/js/perfil.js` |

A imagem original da marca permanece em `assets/images/logo.png`. O Express serve essas páginas como estáticos pela mesma origem. Cada tela mantém seu HTML e CSS próprios; nenhum redirecionamento para um shell alternativo é necessário.

## Contratos usados no backend

As chamadas são same-origin e passam pelo gateway Nginx. Endpoints de API recebem o JWT por `Authorization: Bearer`.

- **Autenticação/cadastro:** `POST /api/auth/login`, `POST /api/auth/signup`.
- **Saldo/perfil de conta:** `GET /api/accounts/balance/me`, `GET /api/accounts/me`.
- **Extrato/comprovante:** `GET /api/accounts/transactions?limit=...`, `GET /api/accounts/transactions/:id`.
- **Destinatários e transferências:** `GET /api/accounts/lookup/:identifier`, `POST /api/accounts/transfers`.
- **Pagamentos simulados:** `POST /api/payments/create` com `billerName` e `amountCents`.
- **Pix:** `GET/POST /api/accounts/pix/keys`, `DELETE /api/accounts/pix/keys/:id`, `POST /api/accounts/pix/transfers`.
- **Troca de senha:** `PUT /api/auth/password`, exige JWT, senha atual e nova senha.

As transferências, pagamentos e Pix geram uma chave `Idempotency-Key` quando a API suporta o cabeçalho. Os dados e todas as operações são fictícios, não há conexão com sistemas bancários reais.

## Funcionalidades integradas e limites explícitos

O frontend mantém as oito telas bancárias e integra os JavaScripts com os contratos disponíveis no backend atual. As operações financeiras permanecem no backend; o navegador não é fonte de verdade de saldo nem de ledger.

- **Autenticação:** login e cadastro local, sessão JWT e troca autenticada de senha para contas locais. Google OAuth é iniciado pelo backend quando as credenciais estão configuradas.
- **Conta e movimentações:** consulta de perfil, saldo, extrato, destinatário e comprovante; transferência imediata autenticada com confirmação do destinatário.
- **Pagamentos e Pix:** pagamentos demonstrativos pelo `payments-service`; criação, listagem, exclusão de chaves e transferência Pix pelo `accounts-api`. Operações compatíveis enviam `Idempotency-Key`.
- **Perfil e segurança:** o JavaScript do perfil monta seções de gerenciamento de chaves Pix, contato e preferências de notificação, verificação de telefone, configuração/ativação/desativação de MFA TOTP, consulta/revogação de sessões, histórico de acessos e transferências agendadas.
- **MFA transacional:** quando habilitado no perfil, operações transacionais compatíveis exigem `X-Transaction-TOTP` com código válido. A interface web configura o MFA; o app mobile solicita o código na confirmação.
- **Telefone/SMS:** a verificação depende de `SMS_PROVIDER_URL` e `SMS_PROVIDER_TOKEN` em `infra/.env`. Sem provedor configurado, o backend não simula envio de SMS.
- **Limite financeiro:** contas, saldos, chaves e pagamentos são fictícios. Não existe integração com SPI/DICT, boleto real ou movimentação de dinheiro.

O perfil ainda monta dinamicamente seções complexas de segurança, evitando uma migração de framework desnecessária. A funcionalidade efetiva depende das rotas e configurações descritas em [apps/backend/README.md](../backend/README.md) e [docs/pix-api.md](../../docs/pix-api.md).

## Validação de comportamento e contratos

A CI executa `scripts/test-frontend-integration.cjs`, que:
- verifica identidade CJ Bank, rotas reais, links sem placeholder e campos essenciais no HTML;
- confere CSS comum e específico, JavaScript compartilhado e específico, ordem de carregamento e logo;
- verifica contratos de APIs, incluindo comprovantes, pagamentos simulados, Pix, troca de senha e MFA transacional com modal.

Execute localmente, sem subir Docker:

```bash
node scripts/test-frontend-integration.cjs
```

Esse teste é complementar: valida contratos estáticos e navegação, enquanto o smoke test da CI verifica se páginas/assets são servidos pelo gateway e os testes do backend verificam seus serviços.

## Executar

Na raiz do projeto, configure `infra/.env` de acordo com `infra/.env.example` e suba a stack:

```bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build frontend gateway firewall auth-service accounts-api payments-service
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps
```

A página `http://127.0.0.1:8080/` é a landing page. O link de entrada abre `/app.html`, cujo JavaScript mantém a URL histórica e encaminha para `/login.html` ou `/dashboard.html` conforme a sessão; ele também consome o fragmento do Google OAuth sem alterar HTML/CSS. As telas originais podem ser abertas diretamente pelas URLs da tabela. Use contas fictícias. Não use senhas, CPFs ou dinheiro reais.
