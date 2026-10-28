# Frontend — Banco Aurora

O frontend é servido por Express em `apps/frontend`. A implementação funcional usa uma aplicação única em `public/app.html` + `public/app.js`, para manter sessão, tratamento de erros e chamadas HTTP em um só lugar. As rotas de API são encaminhadas pelo gateway Nginx; o navegador não acessa os serviços internos diretamente.

## Rotas de tela

Os nomes das oito telas que existiam na branch `Tiago` continuam acessíveis por URLs compatíveis. O Express redireciona para a aplicação integrada:

| URL compatível | Tela interna |
| --- | --- |
| `/login.html` | Login |
| `/cadastro.html` | Cadastro |
| `/dashboard.html` | Início / dashboard |
| `/conta.html` | Dados da conta e movimentações recentes |
| `/transferencias.html` | Transferência entre contas |
| `/pagamentos.html` | Pagamento simulado |
| `/pix.html` | Transferência Pix e gestão de chaves |
| `/perfil.html` | Perfil e chaves Pix |

A navegação interna usa hash routes: `#/inicio`, `#/conta`, `#/transferir`, `#/pix`, `#/pagar`, `#/extrato`, `#/perfil` e `#/comprovante/:id`.

## Integração com APIs existentes

Todas as chamadas são relativas à mesma origem, passando pelo gateway:

- `POST /api/auth/login` e `POST /api/auth/signup` — autenticação e cadastro.
- `GET /api/accounts/balance/me` e `GET /api/accounts/me` — saldo e perfil da conta autenticada.
- `GET /api/accounts/transactions` e `GET /api/accounts/transactions/:id` — extrato e comprovantes.
- `GET /api/accounts/lookup/:identifier` e `POST /api/accounts/transfers` — consulta de destinatário e transferência.
- `POST /api/payments/create` — pagamento simulado.
- `GET /api/accounts/pix/keys`, `POST /api/accounts/pix/keys`, `DELETE /api/accounts/pix/keys/:id` — gestão de chaves Pix.
- `POST /api/accounts/pix/transfers` — transferência Pix.

As rotas protegidas enviam o JWT em `Authorization: Bearer`. Transferências, pagamentos e Pix enviam chave de idempotência quando suportada pelo contrato do backend.

## Decisões de integração

Os scripts antigos da branch `Tiago` chamavam rotas como `/api/minha-conta`, `/api/transferencias`, `/api/pagamentos/confirmar`, `/api/pix/iniciar` e `/api/perfil`, que não correspondem aos contratos atuais do backend. Alguns também pressupunham MFA, notificações, alteração de senha e dispositivos sem endpoints equivalentes. Em vez de criar APIs fictícias ou simular sucesso no navegador, as telas foram mapeadas para os fluxos que o backend atual realmente oferece.

A aplicação atual mantém os recursos implementados e não afirma suportar MFA de transação, agendamento, consulta real de boleto, edição de perfil ou alteração de senha quando não há endpoint correspondente. A tela Pix usa as rotas reais de transferência e gestão de chaves.

## Executar e validar

Na raiz do projeto:

```bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build frontend gateway firewall
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps
```

Acesse `http://127.0.0.1:8080` e `http://127.0.0.1:8080/app.html`. Verifique os oito aliases de tela e teste cada fluxo com contas fictícias. Não use dados bancários reais: o projeto é um ambiente simulado.
