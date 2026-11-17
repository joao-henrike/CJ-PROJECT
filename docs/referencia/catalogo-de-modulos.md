# CJ-PROJECT — referência de módulos de aplicação na main

> Mapa por arquivo de código/manifesto versionado, gerado em 16/11/2026. Os papéis são descrições da responsabilidade do módulo conforme nome, localização e inspeção dos componentes principais; **não substituem revisão linha a linha ou teste do módulo individual**. Versões em [VERSOES_DEPENDENCIAS_MAIN.md](versoes-e-dependencias.md) e configurações em [MAPA_COMPONENTES_CONFIGURACOES_MAIN.md](catalogo-de-configuracoes.md).

## Fluxo entre camadas

**UI web** (HTML/CSS/JS + Express) → **Nginx gateway** → **APIs** (Auth, Accounts, Payments) → **MariaDB**; mobile Expo compartilha as rotas HTTPS; a biblioteca Python comum é reutilizada pelas APIs. A aplicação `apps/portal` permanece no Git como legado, fora do Compose base. Os testes exercitam componentes isolados e fluxos; não provam dados reais.

## Accounts API — 37 arquivos

| Arquivo | Responsabilidade ou finalidade |
| --- | --- |
| [`apps/backend/accounts-api/accounts_api/__init__.py`](../../apps/backend/accounts-api/accounts_api/__init__.py) | Inicialização do pacote Python |
| [`apps/backend/accounts-api/accounts_api/__main__.py`](../../apps/backend/accounts-api/accounts_api/__main__.py) | Entrypoint uvicorn do serviço |
| [`apps/backend/accounts-api/accounts_api/admin.py`](../../apps/backend/accounts-api/accounts_api/admin.py) | RBAC gerencial, step-up, freeze/unfreeze, auditoria |
| [`apps/backend/accounts-api/accounts_api/banking_extras.py`](../../apps/backend/accounts-api/accounts_api/banking_extras.py) | TOTP, telefone, sessões, histórico e transferências agendadas |
| [`apps/backend/accounts-api/accounts_api/cards.py`](../../apps/backend/accounts-api/accounts_api/cards.py) | Cartões virtuais e pagamento NFC simulado |
| [`apps/backend/accounts-api/accounts_api/domain.py`](../../apps/backend/accounts-api/accounts_api/domain.py) | Entidades/regras invariantes do domínio bancário |
| [`apps/backend/accounts-api/accounts_api/main.py`](../../apps/backend/accounts-api/accounts_api/main.py) | Cria FastAPI app, lifespan, dependências e registries |
| [`apps/backend/accounts-api/accounts_api/metrics.py`](../../apps/backend/accounts-api/accounts_api/metrics.py) | Counters e histogramas Prometheus por serviço |
| [`apps/backend/accounts-api/accounts_api/models.py`](../../apps/backend/accounts-api/accounts_api/models.py) | Modelos de dados/transportes da API |
| [`apps/backend/accounts-api/accounts_api/params.py`](../../apps/backend/accounts-api/accounts_api/params.py) | Parse seguro de query/parametros HTTP |
| [`apps/backend/accounts-api/accounts_api/payloads.py`](../../apps/backend/accounts-api/accounts_api/payloads.py) | Parsing/validação de payload JSON de entrada |
| [`apps/backend/accounts-api/accounts_api/pix.py`](../../apps/backend/accounts-api/accounts_api/pix.py) | Gestão de chaves Pix e transações no ledger simulado |
| [`apps/backend/accounts-api/accounts_api/ports.py`](../../apps/backend/accounts-api/accounts_api/ports.py) | Protocolos/interfaces entre domínio e adapters |
| [`apps/backend/accounts-api/accounts_api/presenters.py`](../../apps/backend/accounts-api/accounts_api/presenters.py) | Conversão da lógica bancária para DTO/JSON de resposta |
| [`apps/backend/accounts-api/accounts_api/repositories.py`](../../apps/backend/accounts-api/accounts_api/repositories.py) | Acesso SQL MariaDB e persistência |
| [`apps/backend/accounts-api/accounts_api/routes.py`](../../apps/backend/accounts-api/accounts_api/routes.py) | Router FastAPI: métodos/endpoints; traduz HTTP para serviços de domínio |
| [`apps/backend/accounts-api/accounts_api/services.py`](../../apps/backend/accounts-api/accounts_api/services.py) | Regras de negócio, autorização de operações e transações |
| [`apps/backend/accounts-api/accounts_api/settings.py`](../../apps/backend/accounts-api/accounts_api/settings.py) | Variáveis do serviço via Pydantic Settings |
| [`apps/backend/accounts-api/pyproject.toml`](../../apps/backend/accounts-api/pyproject.toml) | Config de qualidade pytest/ruff/mypy |
| [`apps/backend/accounts-api/requirements-dev.txt`](../../apps/backend/accounts-api/requirements-dev.txt) | Pins de desenvolvimento/testes Python |
| [`apps/backend/accounts-api/requirements.txt`](../../apps/backend/accounts-api/requirements.txt) | Pins de runtime Python |
| [`apps/backend/accounts-api/tests/__init__.py`](../../apps/backend/accounts-api/tests/__init__.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/integration/__init__.py`](../../apps/backend/accounts-api/tests/integration/__init__.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/integration/conftest.py`](../../apps/backend/accounts-api/tests/integration/conftest.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/integration/test_accounts.py`](../../apps/backend/accounts-api/tests/integration/test_accounts.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/integration/test_hardening.py`](../../apps/backend/accounts-api/tests/integration/test_hardening.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/__init__.py`](../../apps/backend/accounts-api/tests/unit/__init__.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/fakes.py`](../../apps/backend/accounts-api/tests/unit/fakes.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/test_admin.py`](../../apps/backend/accounts-api/tests/unit/test_admin.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/test_banking_extras.py`](../../apps/backend/accounts-api/tests/unit/test_banking_extras.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/test_domain.py`](../../apps/backend/accounts-api/tests/unit/test_domain.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/test_golden.py`](../../apps/backend/accounts-api/tests/unit/test_golden.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/test_payloads_and_presenters.py`](../../apps/backend/accounts-api/tests/unit/test_payloads_and_presenters.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/test_pix.py`](../../apps/backend/accounts-api/tests/unit/test_pix.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/test_services.py`](../../apps/backend/accounts-api/tests/unit/test_services.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/test_settings.py`](../../apps/backend/accounts-api/tests/unit/test_settings.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/accounts-api/tests/unit/test_sql_contract.py`](../../apps/backend/accounts-api/tests/unit/test_sql_contract.py) | Teste de tests; cenário e asserts ficam no arquivo |

## App Mobile — 22 arquivos

| Arquivo | Responsabilidade ou finalidade |
| --- | --- |
| [`apps/mobile/App.js`](../../apps/mobile/App.js) | App React Native: telas, navegação e ações bancárias no cliente |
| [`apps/mobile/api-endpoint.js`](../../apps/mobile/api-endpoint.js) | Valida origem EXPO_PUBLIC_API_URL HTTPS-only |
| [`apps/mobile/app.json`](../../apps/mobile/app.json) | Expo: nome/versão/bundle ID, Android/iOS, permissões e plugins |
| [`apps/mobile/banking-logic.js`](../../apps/mobile/banking-logic.js) | Lógica de UI bancária do mobile |
| [`apps/mobile/components.js`](../../apps/mobile/components.js) | Componentes reutilizáveis mobile |
| [`apps/mobile/design-system.js`](../../apps/mobile/design-system.js) | Tokens de design mobile: cores, tipografia, espaçamento |
| [`apps/mobile/eas.json`](../../apps/mobile/eas.json) | EAS: perfis development/preview/production |
| [`apps/mobile/formatting.js`](../../apps/mobile/formatting.js) | Conversores de formatação de moeda BRL |
| [`apps/mobile/nfc-api.js`](../../apps/mobile/nfc-api.js) | Integra react-native-nfc-manager |
| [`apps/mobile/nfc-api.web.js`](../../apps/mobile/nfc-api.web.js) | Stub web NFC sem acesso nativo |
| [`apps/mobile/package.json`](../../apps/mobile/package.json) | Metadados npm e versões diretas |
| [`apps/mobile/plugins/withCjNetworkSecurity.js`](../../apps/mobile/plugins/withCjNetworkSecurity.js) | Config plugin Android: confiança TLS e política de cleartext em debug/release |
| [`apps/mobile/session-store.js`](../../apps/mobile/session-store.js) | Armazenamento de sessão do app nativo |
| [`apps/mobile/session-store.web.js`](../../apps/mobile/session-store.web.js) | Armazenamento de sessão web |
| [`apps/mobile/styles.js`](../../apps/mobile/styles.js) | Estilos de componentes e layout React Native |
| [`apps/mobile/test/banking-logic.test.cjs`](../../apps/mobile/test/banking-logic.test.cjs) | Teste de mobile; cenário e asserts ficam no arquivo |
| [`apps/mobile/test/mobile-https-contract.test.cjs`](../../apps/mobile/test/mobile-https-contract.test.cjs) | Teste de mobile; cenário e asserts ficam no arquivo |
| [`apps/mobile/vendor/deepmerge/LICENSE.txt`](../../apps/mobile/vendor/deepmerge/LICENSE.txt) | Código de dependência deepmerge vendorizada (ver licença e testes) |
| [`apps/mobile/vendor/deepmerge/index.js`](../../apps/mobile/vendor/deepmerge/index.js) | Código de dependência deepmerge vendorizada (ver licença e testes) |
| [`apps/mobile/vendor/deepmerge/package.json`](../../apps/mobile/vendor/deepmerge/package.json) | Código de dependência deepmerge vendorizada (ver licença e testes) |
| [`apps/mobile/vendor/deepmerge/test/security.test.cjs`](../../apps/mobile/vendor/deepmerge/test/security.test.cjs) | Teste de mobile; cenário e asserts ficam no arquivo |
| [`apps/mobile/web-fonts.js`](../../apps/mobile/web-fonts.js) | Configuração de fontes no web mobile |

## Auth Service — 32 arquivos

| Arquivo | Responsabilidade ou finalidade |
| --- | --- |
| [`apps/backend/auth-service/auth_service/__init__.py`](../../apps/backend/auth-service/auth_service/__init__.py) | Inicialização do pacote Python |
| [`apps/backend/auth-service/auth_service/__main__.py`](../../apps/backend/auth-service/auth_service/__main__.py) | Entrypoint uvicorn do serviço |
| [`apps/backend/auth-service/auth_service/domain.py`](../../apps/backend/auth-service/auth_service/domain.py) | Entidades/regras invariantes do domínio bancário |
| [`apps/backend/auth-service/auth_service/errors.py`](../../apps/backend/auth-service/auth_service/errors.py) | Módulo de aplicação ou configuração versionada; consulte o código |
| [`apps/backend/auth-service/auth_service/google_client.py`](../../apps/backend/auth-service/auth_service/google_client.py) | Cliente OAuth Google e troca de authorization code |
| [`apps/backend/auth-service/auth_service/google_oauth.py`](../../apps/backend/auth-service/auth_service/google_oauth.py) | Validação de Google ID token/JWKS |
| [`apps/backend/auth-service/auth_service/main.py`](../../apps/backend/auth-service/auth_service/main.py) | Cria FastAPI app, lifespan, dependências e registries |
| [`apps/backend/auth-service/auth_service/metrics.py`](../../apps/backend/auth-service/auth_service/metrics.py) | Counters e histogramas Prometheus por serviço |
| [`apps/backend/auth-service/auth_service/models.py`](../../apps/backend/auth-service/auth_service/models.py) | Modelos de dados/transportes da API |
| [`apps/backend/auth-service/auth_service/passwords.py`](../../apps/backend/auth-service/auth_service/passwords.py) | Hashing/verificação de senhas bcrypt |
| [`apps/backend/auth-service/auth_service/payloads.py`](../../apps/backend/auth-service/auth_service/payloads.py) | Parsing/validação de payload JSON de entrada |
| [`apps/backend/auth-service/auth_service/ports.py`](../../apps/backend/auth-service/auth_service/ports.py) | Protocolos/interfaces entre domínio e adapters |
| [`apps/backend/auth-service/auth_service/repositories.py`](../../apps/backend/auth-service/auth_service/repositories.py) | Acesso SQL MariaDB e persistência |
| [`apps/backend/auth-service/auth_service/routes.py`](../../apps/backend/auth-service/auth_service/routes.py) | Router FastAPI: métodos/endpoints; traduz HTTP para serviços de domínio |
| [`apps/backend/auth-service/auth_service/services.py`](../../apps/backend/auth-service/auth_service/services.py) | Regras de negócio, autorização de operações e transações |
| [`apps/backend/auth-service/auth_service/settings.py`](../../apps/backend/auth-service/auth_service/settings.py) | Variáveis do serviço via Pydantic Settings |
| [`apps/backend/auth-service/pyproject.toml`](../../apps/backend/auth-service/pyproject.toml) | Config de qualidade pytest/ruff/mypy |
| [`apps/backend/auth-service/requirements-dev.txt`](../../apps/backend/auth-service/requirements-dev.txt) | Pins de desenvolvimento/testes Python |
| [`apps/backend/auth-service/requirements.txt`](../../apps/backend/auth-service/requirements.txt) | Pins de runtime Python |
| [`apps/backend/auth-service/tests/__init__.py`](../../apps/backend/auth-service/tests/__init__.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/integration/__init__.py`](../../apps/backend/auth-service/tests/integration/__init__.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/integration/conftest.py`](../../apps/backend/auth-service/tests/integration/conftest.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/integration/test_auth.py`](../../apps/backend/auth-service/tests/integration/test_auth.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/integration/test_contract.py`](../../apps/backend/auth-service/tests/integration/test_contract.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/integration/test_google_oauth.py`](../../apps/backend/auth-service/tests/integration/test_google_oauth.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/unit/__init__.py`](../../apps/backend/auth-service/tests/unit/__init__.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/unit/fakes.py`](../../apps/backend/auth-service/tests/unit/fakes.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/unit/test_cpf.py`](../../apps/backend/auth-service/tests/unit/test_cpf.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/unit/test_google_oauth.py`](../../apps/backend/auth-service/tests/unit/test_google_oauth.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/unit/test_passwords.py`](../../apps/backend/auth-service/tests/unit/test_passwords.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/unit/test_services.py`](../../apps/backend/auth-service/tests/unit/test_services.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/auth-service/tests/unit/test_settings.py`](../../apps/backend/auth-service/tests/unit/test_settings.py) | Teste de tests; cenário e asserts ficam no arquivo |

## Auto scaler — 2 arquivos

| Arquivo | Responsabilidade ou finalidade |
| --- | --- |
| [`apps/autoscaler/index.js`](../../apps/autoscaler/index.js) | Consulta RPS no Prometheus e usa Docker Compose para ajustar réplicas |
| [`apps/autoscaler/package.json`](../../apps/autoscaler/package.json) | Metadados npm e versões diretas |

## Biblioteca backend compartilhada — 29 arquivos

| Arquivo | Responsabilidade ou finalidade |
| --- | --- |
| [`apps/backend/common/aurora_common/__init__.py`](../../apps/backend/common/aurora_common/__init__.py) | Biblioteca compartilhada das APIs |
| [`apps/backend/common/aurora_common/asgi.py`](../../apps/backend/common/aurora_common/asgi.py) | Middlewares ASGI e limites de body/labels métricas |
| [`apps/backend/common/aurora_common/auth.py`](../../apps/backend/common/aurora_common/auth.py) | Extrai/valida credenciais do usuário |
| [`apps/backend/common/aurora_common/db.py`](../../apps/backend/common/aurora_common/db.py) | Pool e conexões MariaDB |
| [`apps/backend/common/aurora_common/dbcheck.py`](../../apps/backend/common/aurora_common/dbcheck.py) | Ping, health e disponibilidade SQL |
| [`apps/backend/common/aurora_common/durations.py`](../../apps/backend/common/aurora_common/durations.py) | Parse de TTL/durações |
| [`apps/backend/common/aurora_common/errors.py`](../../apps/backend/common/aurora_common/errors.py) | Modelos de exceção HTTP/negócio |
| [`apps/backend/common/aurora_common/jsonlog.py`](../../apps/backend/common/aurora_common/jsonlog.py) | Logs estruturados com proteção contra dados sensíveis |
| [`apps/backend/common/aurora_common/metrics.py`](../../apps/backend/common/aurora_common/metrics.py) | Registro e exportação Prometheus |
| [`apps/backend/common/aurora_common/netutil.py`](../../apps/backend/common/aurora_common/netutil.py) | Normalização de rede/cliente |
| [`apps/backend/common/aurora_common/runtime.py`](../../apps/backend/common/aurora_common/runtime.py) | Configuração e inicialização ASGI |
| [`apps/backend/common/aurora_common/security.py`](../../apps/backend/common/aurora_common/security.py) | JWT HS256, state OAuth e checks do segredo |
| [`apps/backend/common/aurora_common/settings.py`](../../apps/backend/common/aurora_common/settings.py) | BaseSettings Pydantic; tipagem de ambiente |
| [`apps/backend/common/aurora_common/timefmt.py`](../../apps/backend/common/aurora_common/timefmt.py) | Conversões de tempo |
| [`apps/backend/common/aurora_common/validation.py`](../../apps/backend/common/aurora_common/validation.py) | Validação utilitária |
| [`apps/backend/common/aurora_common/web.py`](../../apps/backend/common/aurora_common/web.py) | FastAPI app, middleware, handlers e métricas |
| [`apps/backend/common/aurora_testing/__init__.py`](../../apps/backend/common/aurora_testing/__init__.py) | Doubles, fakes e helpers de teste da biblioteca compartilhada |
| [`apps/backend/common/aurora_testing/data.py`](../../apps/backend/common/aurora_testing/data.py) | Doubles, fakes e helpers de teste da biblioteca compartilhada |
| [`apps/backend/common/aurora_testing/metrics.py`](../../apps/backend/common/aurora_testing/metrics.py) | Doubles, fakes e helpers de teste da biblioteca compartilhada |
| [`apps/backend/common/aurora_testing/tokens.py`](../../apps/backend/common/aurora_testing/tokens.py) | Doubles, fakes e helpers de teste da biblioteca compartilhada |
| [`apps/backend/common/tests/__init__.py`](../../apps/backend/common/tests/__init__.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/common/tests/test_asgi.py`](../../apps/backend/common/tests/test_asgi.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/common/tests/test_dbcheck.py`](../../apps/backend/common/tests/test_dbcheck.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/common/tests/test_jsonlog.py`](../../apps/backend/common/tests/test_jsonlog.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/common/tests/test_packaging.py`](../../apps/backend/common/tests/test_packaging.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/common/tests/test_security.py`](../../apps/backend/common/tests/test_security.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/common/tests/test_settings_loader.py`](../../apps/backend/common/tests/test_settings_loader.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/common/tests/test_testing_helpers.py`](../../apps/backend/common/tests/test_testing_helpers.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/common/tests/test_utils.py`](../../apps/backend/common/tests/test_utils.py) | Teste de tests; cenário e asserts ficam no arquivo |

## Ferramentas/testes gerais backend — 2 arquivos

| Arquivo | Responsabilidade ou finalidade |
| --- | --- |
| [`apps/backend/pyproject.toml`](../../apps/backend/pyproject.toml) | Config de qualidade pytest/ruff/mypy |
| [`apps/backend/requirements-test.txt`](../../apps/backend/requirements-test.txt) | Módulo de aplicação ou configuração versionada; consulte o código |

## Frontend Web — 35 arquivos

| Arquivo | Responsabilidade ou finalidade |
| --- | --- |
| [`apps/frontend/package.json`](../../apps/frontend/package.json) | Metadados npm e versões diretas |
| [`apps/frontend/public/admin.html`](../../apps/frontend/public/admin.html) | Template HTML da tela admin |
| [`apps/frontend/public/app.html`](../../apps/frontend/public/app.html) | Template HTML da tela app |
| [`apps/frontend/public/app.js`](../../apps/frontend/public/app.js) | Lógica JavaScript do portal |
| [`apps/frontend/public/assets/css/admin.css`](../../apps/frontend/public/assets/css/admin.css) | CSS de layout/componente admin |
| [`apps/frontend/public/assets/css/cadastro.css`](../../apps/frontend/public/assets/css/cadastro.css) | CSS de layout/componente cadastro |
| [`apps/frontend/public/assets/css/conta.css`](../../apps/frontend/public/assets/css/conta.css) | CSS de layout/componente conta |
| [`apps/frontend/public/assets/css/dashboard.css`](../../apps/frontend/public/assets/css/dashboard.css) | CSS de layout/componente dashboard |
| [`apps/frontend/public/assets/css/login.css`](../../apps/frontend/public/assets/css/login.css) | CSS de layout/componente login |
| [`apps/frontend/public/assets/css/motion.css`](../../apps/frontend/public/assets/css/motion.css) | Regras CSS de movimento e reduced-motion |
| [`apps/frontend/public/assets/css/pagamentos.css`](../../apps/frontend/public/assets/css/pagamentos.css) | CSS de layout/componente pagamentos |
| [`apps/frontend/public/assets/css/perfil.css`](../../apps/frontend/public/assets/css/perfil.css) | CSS de layout/componente perfil |
| [`apps/frontend/public/assets/css/pix.css`](../../apps/frontend/public/assets/css/pix.css) | CSS de layout/componente pix |
| [`apps/frontend/public/assets/css/transferencias.css`](../../apps/frontend/public/assets/css/transferencias.css) | CSS de layout/componente transferencias |
| [`apps/frontend/public/assets/js/admin.js`](../../apps/frontend/public/assets/js/admin.js) | Script de interação da tela admin (DOM, API e sessão) |
| [`apps/frontend/public/assets/js/cadastro.js`](../../apps/frontend/public/assets/js/cadastro.js) | Script de interação da tela cadastro (DOM, API e sessão) |
| [`apps/frontend/public/assets/js/conta.js`](../../apps/frontend/public/assets/js/conta.js) | Script de interação da tela conta (DOM, API e sessão) |
| [`apps/frontend/public/assets/js/dashboard.js`](../../apps/frontend/public/assets/js/dashboard.js) | Script de interação da tela dashboard (DOM, API e sessão) |
| [`apps/frontend/public/assets/js/login.js`](../../apps/frontend/public/assets/js/login.js) | Script de interação da tela login (DOM, API e sessão) |
| [`apps/frontend/public/assets/js/motion.js`](../../apps/frontend/public/assets/js/motion.js) | Animações UI progressivas: IntersectionObserver, scroll, parallax, reduced-motion |
| [`apps/frontend/public/assets/js/pagamentos.js`](../../apps/frontend/public/assets/js/pagamentos.js) | Script de interação da tela pagamentos (DOM, API e sessão) |
| [`apps/frontend/public/assets/js/perfil.js`](../../apps/frontend/public/assets/js/perfil.js) | Script de interação da tela perfil (DOM, API e sessão) |
| [`apps/frontend/public/assets/js/pix.js`](../../apps/frontend/public/assets/js/pix.js) | Script de interação da tela pix (DOM, API e sessão) |
| [`apps/frontend/public/assets/js/transferencias.js`](../../apps/frontend/public/assets/js/transferencias.js) | Script de interação da tela transferencias (DOM, API e sessão) |
| [`apps/frontend/public/cadastro.html`](../../apps/frontend/public/cadastro.html) | Template HTML da tela cadastro |
| [`apps/frontend/public/conta.html`](../../apps/frontend/public/conta.html) | Template HTML da tela conta |
| [`apps/frontend/public/dashboard.html`](../../apps/frontend/public/dashboard.html) | Template HTML da tela dashboard |
| [`apps/frontend/public/index.html`](../../apps/frontend/public/index.html) | Template HTML da tela index |
| [`apps/frontend/public/login.html`](../../apps/frontend/public/login.html) | Template HTML da tela login |
| [`apps/frontend/public/pagamentos.html`](../../apps/frontend/public/pagamentos.html) | Template HTML da tela pagamentos |
| [`apps/frontend/public/perfil.html`](../../apps/frontend/public/perfil.html) | Template HTML da tela perfil |
| [`apps/frontend/public/pix.html`](../../apps/frontend/public/pix.html) | Template HTML da tela pix |
| [`apps/frontend/public/styles.css`](../../apps/frontend/public/styles.css) | CSS de layout/componente styles |
| [`apps/frontend/public/transferencias.html`](../../apps/frontend/public/transferencias.html) | Template HTML da tela transferencias |
| [`apps/frontend/server.js`](../../apps/frontend/server.js) | Servidor Express: health, métricas e static assets |

## Gerador de carga — 2 arquivos

| Arquivo | Responsabilidade ou finalidade |
| --- | --- |
| [`apps/load-generator/index.js`](../../apps/load-generator/index.js) | Gera tráfego sintético de login, transferências, pagamento e saldo |
| [`apps/load-generator/package.json`](../../apps/load-generator/package.json) | Metadados npm e versões diretas |

## Payments Service — 19 arquivos

| Arquivo | Responsabilidade ou finalidade |
| --- | --- |
| [`apps/backend/payments-service/payments_service/__init__.py`](../../apps/backend/payments-service/payments_service/__init__.py) | Inicialização do pacote Python |
| [`apps/backend/payments-service/payments_service/__main__.py`](../../apps/backend/payments-service/payments_service/__main__.py) | Entrypoint uvicorn do serviço |
| [`apps/backend/payments-service/payments_service/accounts_client.py`](../../apps/backend/payments-service/payments_service/accounts_client.py) | Cliente HTTP de Payments para Accounts |
| [`apps/backend/payments-service/payments_service/main.py`](../../apps/backend/payments-service/payments_service/main.py) | Cria FastAPI app, lifespan, dependências e registries |
| [`apps/backend/payments-service/payments_service/metrics.py`](../../apps/backend/payments-service/payments_service/metrics.py) | Counters e histogramas Prometheus por serviço |
| [`apps/backend/payments-service/payments_service/payloads.py`](../../apps/backend/payments-service/payments_service/payloads.py) | Parsing/validação de payload JSON de entrada |
| [`apps/backend/payments-service/payments_service/ports.py`](../../apps/backend/payments-service/payments_service/ports.py) | Protocolos/interfaces entre domínio e adapters |
| [`apps/backend/payments-service/payments_service/routes.py`](../../apps/backend/payments-service/payments_service/routes.py) | Router FastAPI: métodos/endpoints; traduz HTTP para serviços de domínio |
| [`apps/backend/payments-service/payments_service/services.py`](../../apps/backend/payments-service/payments_service/services.py) | Regras de negócio, autorização de operações e transações |
| [`apps/backend/payments-service/payments_service/settings.py`](../../apps/backend/payments-service/payments_service/settings.py) | Variáveis do serviço via Pydantic Settings |
| [`apps/backend/payments-service/pyproject.toml`](../../apps/backend/payments-service/pyproject.toml) | Config de qualidade pytest/ruff/mypy |
| [`apps/backend/payments-service/requirements-dev.txt`](../../apps/backend/payments-service/requirements-dev.txt) | Pins de desenvolvimento/testes Python |
| [`apps/backend/payments-service/requirements.txt`](../../apps/backend/payments-service/requirements.txt) | Pins de runtime Python |
| [`apps/backend/payments-service/tests/__init__.py`](../../apps/backend/payments-service/tests/__init__.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/payments-service/tests/integration/__init__.py`](../../apps/backend/payments-service/tests/integration/__init__.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/payments-service/tests/integration/test_payments_http.py`](../../apps/backend/payments-service/tests/integration/test_payments_http.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/payments-service/tests/unit/__init__.py`](../../apps/backend/payments-service/tests/unit/__init__.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/payments-service/tests/unit/test_payments.py`](../../apps/backend/payments-service/tests/unit/test_payments.py) | Teste de tests; cenário e asserts ficam no arquivo |
| [`apps/backend/payments-service/tests/unit/test_settings.py`](../../apps/backend/payments-service/tests/unit/test_settings.py) | Teste de tests; cenário e asserts ficam no arquivo |

## Portal legado — 6 arquivos

| Arquivo | Responsabilidade ou finalidade |
| --- | --- |
| [`apps/portal/package.json`](../../apps/portal/package.json) | Metadados npm e versões diretas |
| [`apps/portal/public/app.html`](../../apps/portal/public/app.html) | Template HTML da tela app |
| [`apps/portal/public/app.js`](../../apps/portal/public/app.js) | Lógica JavaScript do portal |
| [`apps/portal/public/index.html`](../../apps/portal/public/index.html) | Template HTML da tela index |
| [`apps/portal/public/styles.css`](../../apps/portal/public/styles.css) | CSS de layout/componente styles |
| [`apps/portal/server.js`](../../apps/portal/server.js) | Servidor Express: health, métricas e static assets |

## Contratos transversais

- `settings.py` usa Pydantic Settings; `main.py` inicia dependências e middlewares; `routes.py` descreve endpoints; `services.py` implementa regras; `repositories.py` persiste no banco; `metrics.py` exporta séries ao Prometheus.
- A autorização é aplicada no backend; esconder elementos HTML/JS não é controle de acesso.
- `banking_extras.py` possui worker de agendamentos por processo; toda execução concorrente deve ser validada com transações/locks SQL.
- No frontend, `motion.js` aplica movimento progressivo com `prefers-reduced-motion`; os scripts de tela aplicam fetch same-origin. CSS/JS não são garantias de segurança do servidor.
- NFC em `react-native-nfc-manager` exige development build e device; o stub web é diferente da integração nativa.
- Para saber cada versão de biblioteca, usar lockfiles, requirements e imagens Docker, não inferir de imports.

A árvore integral, inclusive configurações de rede/observabilidade/DB/scripts/documentos, está em [INVENTARIO_ARQUIVOS_MAIN.md](../historico/auditorias/inventario-2026-11-16.md).
