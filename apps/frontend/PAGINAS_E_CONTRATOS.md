# Frontend Web — telas, scripts e contratos da main

> **Tecnologia:** Node.js/Express com HTML/CSS/JavaScript estáticos; imagem `node:24.22.2-alpine3.24`, Express `^4.22.3` e `prom-client` `^15.1.3` declarados em [package.json](package.json). Use [package-lock.json](package-lock.json) para a versão npm resolvida. **Não há bundler React/Vite neste frontend.** O servidor é [server.js](server.js), e os arquivos web estão em [public/](public/).

## Novo cadastro em três etapas

A tela [`cadastro.html`](public/cadastro.html) solicita CPF/nome, e-mail **obrigatório**, telefone **opcional**, senha e o código OTP recebido por e-mail. O [`cadastro.js`](public/assets/js/cadastro.js) chama `POST /api/auth/signup/start`, mostra a etapa de código e chama `POST /api/auth/signup/verify`. Reenvios usam `POST /api/auth/signup/resend` com cooldown de 60 segundos; a sessão só é armazenada após receber `201` da confirmação. Recarregar a página durante a etapa de confirmação perde o challenge na memória do browser; é necessário solicitar novo registro quando o anterior expirar.

Sem SMTP real configurado no Auth Service, a UI mostra a mensagem HTTP 503 e **não** permite criar conta sem verificação. O backend é responsável por aplicar a regra, não apenas o JavaScript. [Guia SMTP e segurança do cadastro](../../docs/EMAIL_VERIFICATION_SMTP.md).

## 1. Caminho de rede e responsabilidades

`Firefox https://cjbank.com` → `tls-edge:443` → `firewall:8082` → `gateway:80` → `frontend:3000`.

- O Express serve o diretório `/app/public`, responde `/health` e publica métricas `/metrics` para Prometheus.
- A interface chama APIs por rotas relativas `/api/*` na **mesma origem**. Quem autentica/autoriza e altera saldo é o backend FastAPI, não o navegador.
- `frontend` é construído pelo Dockerfile e executado como usuário `node` não-root; `RUN chmod -R a+rX /app/public` garante leitura dos assets após um clone com `umask 077`.
- A UI de demonstração é compatível com desktop/mobile responsivo, mas não equivale ao [aplicativo Expo/React Native](../mobile/README.md).

## 2. Componentes e páginas

| Página | Comportamento principal | Script(s) relacionado(s) | CSS |
| --- | --- | --- | --- |
| [`index.html`](public/index.html) | Landing institucional, recursos, segurança, FAQ, entrada no app; mantém disclaimer de simulação | [`assets/js/motion.js`](public/assets/js/motion.js) | CSS embutido + [`assets/css/motion.css`](public/assets/css/motion.css) |
| [`app.html`](public/app.html) | Shell histórico SPA-like: login/cadastro, extrato, transferência, pagamento, perfil e Pix | [`app.js`](public/app.js), motion.js | [`styles.css`](public/styles.css) e motion.css |
| [`login.html`](public/login.html) | Login local e opção OAuth Google | [`login.js`](public/assets/js/login.js) | [`login.css`](public/assets/css/login.css) |
| [`cadastro.html`](public/cadastro.html) | Cadastro de conta fictícia | [`cadastro.js`](public/assets/js/cadastro.js) | [`cadastro.css`](public/assets/css/cadastro.css) |
| [`dashboard.html`](public/dashboard.html) | Conta/saldo, transações e navegação pós-login | [`dashboard.js`](public/assets/js/dashboard.js) | [`dashboard.css`](public/assets/css/dashboard.css) |
| [`conta.html`](public/conta.html) | Perfil da conta e detalhes bancários fictícios | [`conta.js`](public/assets/js/conta.js) | [`conta.css`](public/assets/css/conta.css) |
| [`transferencias.html`](public/transferencias.html) | Buscar destinatário e confirmar transferência entre contas fictícias | [`transferencias.js`](public/assets/js/transferencias.js) | [`transferencias.css`](public/assets/css/transferencias.css) |
| [`pagamentos.html`](public/pagamentos.html) | Pagamentos demonstrativos por Payments API | [`pagamentos.js`](public/assets/js/pagamentos.js) | [`pagamentos.css`](public/assets/css/pagamentos.css) |
| [`pix.html`](public/pix.html) | Chaves e transferências Pix locais, sem SPI/DICT | [`pix.js`](public/assets/js/pix.js) | [`pix.css`](public/assets/css/pix.css) |
| [`perfil.html`](public/perfil.html) | MFA TOTP, sessões, telefone, preferências, agendamentos | [`perfil.js`](public/assets/js/perfil.js) | [`perfil.css`](public/assets/css/perfil.css) |
| [`admin.html`](public/admin.html) | Console gerencial sujeito a RBAC e step-up | [`admin.js`](public/assets/js/admin.js) | [`admin.css`](public/assets/css/admin.css) |

**Atenção:** a tabela descreve os arquivos e seus papéis; endpoints específicos e seus critérios de autorização são definidos nos routers Python e devem ser verificados em [API e fluxos](../../docs/API_FLUXOS_DADOS_MAIN.md), não inferidos de botões.

## 3. Animação acessível, assets e versões

- `motion.js` e `motion.css`: revelação progressiva, indicador de scroll, parallax moderado, `IntersectionObserver` e respeito a `prefers-reduced-motion`.
- `public/assets/images/logo.png`: identidade visual usada nas telas internas.
- `index.html`: a faixa superior redundante “Experiência demonstrativa / Operações fictícias” foi **removida** da main; o aviso acadêmico segue na landing.
- A imagem de banner usada no README GitHub está em `assets/cj-bank-banner.jpg` na **raiz** do repositório, não no frontend Express.
- Uso de fonte Google via `fonts.googleapis.com` nas páginas consultadas implica dependência opcional da rede para fontes; estilos locais/fallback devem continuar legíveis offline.
- O lock npm fixa dependências diretas e transitivas; a tag de Node está declarada, o digest Docker não está pinado.

## 4. Contratos HTTP e segurança

| Fluxo | Gateway encaminha para | Controle real |
| --- | --- | --- |
| Cadastro e login | `/api/auth/*` → `auth-service` | JWT, bcrypt, sessões persistidas e validações |
| Conta, saldo e extrato | `/api/accounts/*` → `accounts-api` | Identidade do titular derivada do token |
| Transferência e Pix | `/api/accounts/*` / `/api/pix/*` → `accounts-api` | Autorização, idempotência, MFA opcional, transação SQL |
| Pagamento | `/api/payments/*` → `payments-service` → `accounts-api` | Ledger da Accounts API |
| Gerência | `/api/accounts/admin/*` | RBAC/step-up no backend, não confiança na interface |

Não colocar JWT em URLs/logs. Uma tela escondida não constitui autorização; o backend deve negar acesso indevido. O sistema é simulado, sem transações financeiras reais.

## 5. Testar a interface sem destruir dados

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1

# Contratos estáticos (executar com Node disponível no host)
node scripts/test-frontend-integration.cjs
node scripts/test-frontend-motion.cjs
node scripts/test-admin-console.cjs

# Contratos de UI servida pela stack HTTPS:
curl --noproxy '*' -fsS -o /dev/null \
  -w 'Landing HTTP %{http_code}\n' https://cjbank.com/
curl --noproxy '*' -fsS -o /dev/null \
  -w 'Login HTTP %{http_code}\n' https://cjbank.com/login.html

# Logs atuais:
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml logs --tail=80 frontend
```

Para reconstruir **somente frontend** depois de um `git pull` revisado, execute o comando `up -d --build --no-deps frontend` com os três overlays, conforme [runbook de deploy](../../docs/runbooks/DEPLOY_ATUALIZACAO.md). Não remove bancos nem volumes.

## 6. Incidentes conhecidos e critérios de aceite

- **HTTP 500 `/`:** `EACCES` em `index.html`, corrigido no Dockerfile. Diagnóstico em [FRONTEND_HTTP500.md](../../docs/playbooks/FRONTEND_HTTP500.md).
- **Login HTTP 200 mas falha funcional:** investigar Auth/MariaDB/sessão, não somente frontend.
- **“No data” em cards:** investigar APIs/Prometheus, não afirmar que CSS é a causa.
- **Versões e design:** alterar templates/CSS pode quebrar contratos de teste antigos que congelam arquivos/seletores; executar testes após cada mudança.
- **Aceite:** páginas renderizadas sem 5xx, assets acessíveis por usuário `node`, ações de navegação funcionais e fluxos bancários **fictícios** validados separadamente contra APIs.

Voltar ao [README do frontend](README.md), [catálogo global de módulos](../../docs/CATALOGO_MODULOS_APLICACAO_MAIN.md) e [playbooks](../../docs/playbooks/README.md).
