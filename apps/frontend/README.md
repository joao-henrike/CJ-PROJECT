# Frontend — Banco Aurora

> **Atualizado em 14/11/2026:** operação web local HTTPS validada em `https://cjbank.com`, sem porta na URL; [guia de validações, certificados e histórico](../../docs/HTTPS_LOCAL_CJBANK.md). As telas originais seguem preservadas, sem redesign nesta mudança.

O frontend é servido pelo Express em `apps/frontend`. A primeira integração importou as oito telas históricas da branch `Tiago`; **a main atual recebeu alterações posteriores**, incluindo a landing e os controles de acessibilidade. Por isso, a preservação byte a byte deve ser entendida como **registro histórico da importação**, não como garantia de que todos os arquivos continuam idênticos hoje. A integração com as APIs é feita nos JavaScripts de cada tela, mais um endpoint de backend para troca de senha autenticada.

## Atualização da landing page e correção de HTTP 500 — main, novembro de 2026

A landing `public/index.html` **foi alterada após a preservação histórica das telas**: removemos a faixa redundante `utility-bar` (“Experiência demonstrativa” / “Operações fictícias”) e seus estilos. Por isso, a descrição histórica de arquivos originalmente preservados byte a byte **não deve ser interpretada como o estado atual de `index.html`**. O aviso de operações fictícias permanece na página.

Em uma instalação Kali, `/` devolvia HTTP 500, enquanto login e APIs estavam HTTP 200. Os logs do frontend demonstraram `EACCES: permission denied, open '/app/public/index.html'`. O [Dockerfile](Dockerfile) passou a executar `RUN chmod -R a+rX /app/public` antes de `USER node`, garantindo leitura dos assets estáticos pelo processo não-root.

Rebuild seletivo com os mesmos overlays HTTPS e sem tocar nos volumes de banco:

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
git status -sb
git pull --ff-only origin main || exit 1
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml \
  up -d --build --no-deps frontend
curl --noproxy '*' -fsS -o /dev/null -w 'Landing HTTP %{http_code}\n' https://cjbank.com/
```

Confirmar HTTP 200 e recarregar Firefox com Ctrl+Shift+R. A mudança no Dockerfile corrige a legibilidade **dentro da imagem**, sem usar `chmod 777`, sem mudar o usuário do servidor e sem expor segredos. Consulte [playbook HTTP 500](../../docs/playbooks/FRONTEND_HTTP500.md).

## Próxima fase planejada: modernização visual

Em 03/11/2026 foram registradas **8 referências WEB originais e 14 referências MOBILE de apps bancários/financeiros (22 no total)** para uma modernização posterior das interfaces web e do aplicativo Expo/React Native. A lista integral, a separação por plataforma, o roteiro de UX e os cuidados com a CI estão em [`docs/FRONTEND_REDESIGN_REFERENCES.md`](../../docs/FRONTEND_REDESIGN_REFERENCES.md). **Ainda não há autorização de implementação**; as telas e os contratos existentes devem permanecer intactos até a decisão de iniciar essa fase. Ao redesenhar, rever os testes que congelam os hashes do visual original, mantendo cobertura de comportamento e integrações.

Para a descrição de **cada tela, CSS, JavaScript, contrato HTTP e validação**, consulte o [manual de páginas e contratos](PAGINAS_E_CONTRATOS.md).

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

O frontend mantém as oito telas originais e integra os JavaScripts com os contratos disponíveis no backend atual. As operações financeiras permanecem no backend; o navegador não é fonte de verdade de saldo nem de ledger.

- **Autenticação:** login e cadastro local, sessão JWT e troca autenticada de senha para contas locais. Google OAuth é iniciado pelo backend quando as credenciais estão configuradas.
- **Conta e movimentações:** consulta de perfil, saldo, extrato, destinatário e comprovante; transferência imediata autenticada com confirmação do destinatário.
- **Pagamentos e Pix:** pagamentos demonstrativos pelo `payments-service`; criação, listagem, exclusão de chaves e transferência Pix pelo `accounts-api`. Operações compatíveis enviam `Idempotency-Key`.
- **Perfil e segurança:** o JavaScript do perfil monta seções de gerenciamento de chaves Pix, contato e preferências de notificação, verificação de telefone, configuração/ativação/desativação de MFA TOTP, consulta/revogação de sessões, histórico de acessos e transferências agendadas.
- **MFA transacional:** quando habilitado no perfil, operações transacionais compatíveis exigem `X-Transaction-TOTP` com código válido. A interface web configura o MFA; o app mobile solicita o código na confirmação.
- **Telefone/SMS:** a verificação depende de `SMS_PROVIDER_URL` e `SMS_PROVIDER_TOKEN` em `infra/.env`. Sem provedor configurado, o backend não simula envio de SMS.
- **Limite financeiro:** contas, saldos, chaves e pagamentos são fictícios. Não existe integração com SPI/DICT, boleto real ou movimentação de dinheiro.

O perfil injeta dinamicamente alguns controles no DOM para integrar recursos sem alterar o HTML/CSS original preservado. A funcionalidade efetiva depende das rotas e configurações descritas em [apps/backend/README.md](../backend/README.md) e [docs/pix-api.md](../../docs/pix-api.md).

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

## Executar frontend com HTTPS local (recomendado no Debian)

```bash
cd ~/Projects/CJ-PROJECT
git status -sb
git pull --ff-only origin main
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh
```

A página inicial é `https://cjbank.com/`, com encaminhamento do `/app.html` a `/login.html` ou `/dashboard.html` dependendo da sessão. A URL personalizada usa `/etc/hosts` e certificado da CA local, portanto **só funciona no host Debian configurado**. O TLS termina em `tls-edge`, que encaminha para firewall/gateway; requisições JavaScript `fetch('/api/...')` preservam a mesma origem HTTPS. Os endpoints de login, dashboard e APIs responderam **HTTP 200** pelo domínio local nos testes do operador; a **interação de login + saldo + extrato no Firefox nessa origem permanece pendente**.

Para teste manual, abra `https://cjbank.com` no Firefox após reiniciá-lo e use `F12 → Rede` para verificar que as requisições `/api/auth/login` e `/api/accounts/me` não tentam usar HTTP ou `localhost:8080`. Nunca compartilhe JWT, senha nem sessões nos relatórios.

## Executar (modo HTTP base histórico)

Na raiz do projeto, configure `infra/.env` de acordo com `infra/.env.example` e suba a stack:

```bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build frontend gateway firewall auth-service accounts-api payments-service
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps
```

A página `http://127.0.0.1:8080/` é a landing page. O link de entrada abre `/app.html`, cujo JavaScript mantém a URL histórica e encaminha para `/login.html` ou `/dashboard.html` conforme a sessão; ele também consome o fragmento do Google OAuth sem alterar HTML/CSS. As telas originais podem ser abertas diretamente pelas URLs da tabela. Use contas fictícias. Não use senhas, CPFs ou dinheiro reais.
