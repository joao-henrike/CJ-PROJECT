# Frontend — Banco Aurora

O frontend é servido pelo Express em `apps/frontend`. As oito telas originais da branch `Tiago` foram copiadas para `apps/frontend/public`; **todos os arquivos HTML, CSS e a imagem original foram preservados byte a byte**. A integração com as APIs é feita nos JavaScripts de cada tela, mais um endpoint de backend para troca de senha autenticada.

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

## Segurança, contatos e operações agendadas

A tela de perfil oferece e-mail/telefone de contato, preferências, configuração TOTP, histórico de acessos, sessões revogáveis e saldo disponível/bloqueado. Para habilitar MFA, configure-o na seção de segurança; transferências, Pix e pagamentos passam a pedir o código TOTP. O telefone só pode virar chave Pix após verificação por SMS real via SMS_PROVIDER_URL e SMS_PROVIDER_TOKEN.

A página de transferências permite escolher uma data futura. O backend reserva esse valor e executa o agendamento no ledger demonstrativo; a área de perfil permite listar e cancelar os agendamentos.

## Limites funcionais explícitos

Os scripts antigos da branch `Tiago` apontavam para rotas que não existem no backend atual. Eles foram adaptados nos arquivos JS, preservando os HTML/CSS. Não foi inventado comportamento no navegador para encobrir APIs ausentes.

- O backend aceita transferências imediatas; agendamento futuro não é oferecido pelo endpoint atual.
- Pagamentos são registros simulados. Não existe consulta a código de barras/boletos reais.
- Pix suporta as chaves e os identificadores que o `accounts-api` consegue resolver; chave de telefone não é suportada atualmente.
- O backend ainda não oferece MFA de transação, histórico de acessos, lista de dispositivos, preferências de segurança, e-mail/telefone do perfil ou saldo bloqueado/saldo após transação.
- A troca de senha está integrada para credenciais locais; login social não tem senha local para alterar.
- Campos auxiliares estritamente necessários (por exemplo, nome completo no cadastro e beneficiário/valor do pagamento simulado) podem ser inseridos pelo JavaScript em runtime; os arquivos fonte HTML e CSS não são editados para isso.

## Validação e preservação visual

A CI executa `scripts/test-frontend-integration.cjs`, que:
- compara os Git blob hashes das oito páginas HTML, oito folhas CSS e logo com a versão original da branch `Tiago`;
- confere que cada tela continua referenciando sua folha CSS, seu JavaScript e o logo;
- verifica contratos importantes das chamadas ao backend, incluindo o comprovante, o pagamento simulado, Pix e troca de senha.

Execute localmente, sem subir Docker:

```bash
node scripts/test-frontend-integration.cjs
```

Esse teste é complementar: valida preservação dos arquivos e contratos estáticos, enquanto o smoke test da CI verifica se páginas/assets são servidos pelo gateway e os testes do backend verificam seus serviços.

## Executar

Na raiz do projeto, configure `infra/.env` de acordo com `infra/.env.example` e suba a stack:

```bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build frontend gateway firewall auth-service accounts-api payments-service
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps
```

A página `http://127.0.0.1:8080/` é a landing page. O link de entrada abre `/app.html`, cujo JavaScript mantém a URL histórica e encaminha para `/login.html` ou `/dashboard.html` conforme a sessão; ele também consome o fragmento do Google OAuth sem alterar HTML/CSS. As telas originais podem ser abertas diretamente pelas URLs da tabela. Use contas fictícias. Não use senhas, CPFs ou dinheiro reais.
