# CJ-PROJECT — versões de tecnologias, imagens e dependências da main

> Inventário estático extraído de Compose, Dockerfiles (consultados) e manifests/locks em 16/11/2026. **Versão declarada não comprova versão do processo executado.** Imagens Docker sem digest podem ser atualizadas mantendo a mesma tag. Não contém segredos do .env.

## 1. Imagens Docker declaradas nos modos de execução

| Compose/overlay | Tag literal |
| --- | --- |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `nginx:1.30.6-alpine3.24-slim` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `nginx:1.30.6-alpine3.24-slim` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `nginx:1.30.6-alpine3.24-slim` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `mariadb:11.4` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `postgres:16-alpine` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `zabbix/zabbix-server-pgsql:alpine-7.4.16` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `zabbix/zabbix-web-nginx-pgsql:alpine-7.4.16` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `zabbix/zabbix-agent2:alpine-7.4.16` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `python:3.12-alpine` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `prom/prometheus:v3.13.5` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `prom/alertmanager:v0.34.1` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `prom/node-exporter:v1.12.1` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `ghcr.io/google/cadvisor:v0.60.6` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `grafana/grafana:13.2.4` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `grafana/loki:3.7.8` |
| [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | `grafana/alloy:v1.21.3` |
| [`infra/docker-compose.https.yml`](../../infra/docker-compose.https.yml) | `nginx:1.30.6-alpine3.24-slim` |
| [`infra/docker-compose.test.yml`](../../infra/docker-compose.test.yml) | `mariadb:11.4` |

## 2. Imagens base dos Dockerfiles

| Dockerfile | Tag de base | Aplicação |
| --- | --- | --- |
| [`apps/frontend/Dockerfile`](../../apps/frontend/Dockerfile) | `node:24.22.2-alpine3.24` | Express e prom-client, frontend web |
| [`apps/portal/Dockerfile`](../../apps/portal/Dockerfile) | `node:24.22.2-alpine3.24` | Portal legado |
| [`apps/load-generator/Dockerfile`](../../apps/load-generator/Dockerfile) | `node:24.22.2-alpine3.24` | Gerador de carga |
| [`apps/autoscaler/Dockerfile`](../../apps/autoscaler/Dockerfile) | `node:24.22.2-alpine3.24` | Docker CLI e escalonamento por Prometheus |
| [`apps/mobile/Dockerfile`](../../apps/mobile/Dockerfile) | `node:22-bookworm-slim` | Expo/Metro; patch Node não fixado na tag |
| [`apps/backend/auth-service/Dockerfile`](../../apps/backend/auth-service/Dockerfile) | `python:3.12-slim` | API de autenticação |
| [`apps/backend/accounts-api/Dockerfile`](../../apps/backend/accounts-api/Dockerfile) | `python:3.12-slim` | API transacional |
| [`apps/backend/payments-service/Dockerfile`](../../apps/backend/payments-service/Dockerfile) | `python:3.12-slim` | API de pagamentos |
| [`apps/backend/Dockerfile.test`](../../apps/backend/Dockerfile.test) | `python:3.12-slim` | Testes integrados |
| [`monitoring/mitre/receiver/Dockerfile`](../../monitoring/mitre/receiver/Dockerfile) | `python:3.12-slim` | Webhook MITRE opcional |

**Nota:** `python:3.12-slim`, `node:22-bookworm-slim`, `mariadb:11.4` e `postgres:16-alpine` não fixam o patch/OS exato. Os pins de nomes/tags não fixam digests de imagem.

## 3. Python: todos os pacotes diretos dos serviços

### [`apps/backend/auth-service/requirements.txt`](../../apps/backend/auth-service/requirements.txt)

| Pacote | Versão exata requerida | Finalidade no código |
| --- | --- | --- |
| `fastapi` | `0.162.0` | framework HTTP |
| `starlette` | `1.10.0` | servidor ASGI interno; fixado em versão com correções de segurança |
| `uvicorn` | `0.54.0` | servidor ASGI |
| `pydantic` | `2.14.2` | validacao de dados |
| `pydantic-settings` | `2.16.2` | configuracao por variaveis de ambiente |
| `asyncmy` | `0.2.17` | driver MariaDB; atualiza correção de SQL injection no escape_dict |
| `PyJWT[crypto]` | `2.15.1` | JWT (HS256 do sistema) e ID token do Google (RS256, exige `cryptography`) |
| `cryptography` | `50.0.2` | JWT/Google token verification, version pinned for reproducible builds |
| `bcrypt` | `4.2.1` | hash de senhas |
| `httpx` | `0.28.1` | troca do code OAuth com o Google |
| `prometheus-client` | `0.26.0` | metricas |

### [`apps/backend/accounts-api/requirements.txt`](../../apps/backend/accounts-api/requirements.txt)

| Pacote | Versão exata requerida | Finalidade no código |
| --- | --- | --- |
| `fastapi` | `0.162.0` | framework HTTP |
| `starlette` | `1.10.0` | servidor ASGI interno; fixado em versão com correções de segurança |
| `uvicorn` | `0.54.0` | servidor ASGI |
| `pydantic` | `2.14.2` | validacao de dados |
| `pydantic-settings` | `2.16.2` | configuracao por variaveis de ambiente |
| `asyncmy` | `0.2.17` | driver MariaDB; atualiza correção de SQL injection no escape_dict |
| `PyJWT` | `2.15.1` | validacao dos JWT (HS256, so stdlib: nao precisa de cryptography) |
| `prometheus-client` | `0.26.0` | metricas |
| `cryptography` | `50.0.2` | criptografia autenticada dos segredos TOTP em repouso |
| `httpx` | `0.28.1` | entrega de OTP por SMS ao provedor configurado |

### [`apps/backend/payments-service/requirements.txt`](../../apps/backend/payments-service/requirements.txt)

| Pacote | Versão exata requerida | Finalidade no código |
| --- | --- | --- |
| `fastapi` | `0.162.0` | framework HTTP |
| `starlette` | `1.10.0` | servidor ASGI interno; fixado em versão com correções de segurança |
| `uvicorn` | `0.54.0` | servidor ASGI |
| `pydantic` | `2.14.2` | validacao de dados |
| `pydantic-settings` | `2.16.2` | configuracao por variaveis de ambiente |
| `httpx` | `0.28.1` | cliente HTTP para o accounts-api |
| `prometheus-client` | `0.26.0` | metricas |

**Outros ambientes:** [`apps/backend/requirements-test.txt`](../../apps/backend/requirements-test.txt) inclui os pacotes dos três serviços, `pytest==9.2.0` e `httpx==0.28.1`. Os manifests `apps/backend/*/requirements-dev.txt` definem Ruff, mypy e pytest para desenvolvimento. O receptor MITRE em [`monitoring/mitre/receiver/requirements.txt`](../../monitoring/mitre/receiver/requirements.txt) usa `fastapi`, `uvicorn[standard]` e `PyYAML` **sem versões fixadas**. `apps/backend/pyproject.toml` configura Python 3.12 para Ruff/mypy.

## 4. npm: cada dependência do lockfile

> `package.json` expressa ranges `^`/`~`; cada `package-lock.json` expressa a versão de resolução do pacote e suas dependências diretas/transitivas. A árvore efetivamente instalada pode excluir pacotes de dev ou opcionais por plataforma. Entradas `file:` locais podem não possuir campo `version`.

### apps/frontend — [`apps/frontend/package-lock.json`](../../apps/frontend/package-lock.json)

- Lockfile v3; versão do pacote raiz `0.1.0`; **72 entradas**.
- Dependências diretas: `express: ^4.22.3`, `prom-client: ^15.1.3`.

| Caminho do pacote no lock | Versão resolvida |
| --- | --- |
| `node_modules/@opentelemetry/api` | `1.9.1` |
| `node_modules/accepts` | `1.3.8` |
| `node_modules/array-flatten` | `1.1.1` |
| `node_modules/bintrees` | `1.0.2` |
| `node_modules/body-parser` | `1.20.9` |
| `node_modules/bytes` | `3.1.2` |
| `node_modules/call-bind-apply-helpers` | `1.0.2` |
| `node_modules/call-bound` | `1.0.4` |
| `node_modules/content-disposition` | `0.5.4` |
| `node_modules/content-type` | `1.0.5` |
| `node_modules/cookie` | `0.7.2` |
| `node_modules/cookie-signature` | `1.0.7` |
| `node_modules/debug` | `2.6.9` |
| `node_modules/depd` | `2.0.0` |
| `node_modules/destroy` | `1.2.0` |
| `node_modules/dunder-proto` | `1.0.1` |
| `node_modules/ee-first` | `1.1.1` |
| `node_modules/encodeurl` | `2.0.0` |
| `node_modules/es-define-property` | `1.0.1` |
| `node_modules/es-errors` | `1.3.0` |
| `node_modules/es-object-atoms` | `1.1.2` |
| `node_modules/escape-html` | `1.0.3` |
| `node_modules/etag` | `1.8.1` |
| `node_modules/express` | `4.22.3` |
| `node_modules/finalhandler` | `1.3.2` |
| `node_modules/forwarded` | `0.2.0` |
| `node_modules/fresh` | `0.5.2` |
| `node_modules/function-bind` | `1.1.2` |
| `node_modules/get-intrinsic` | `1.3.0` |
| `node_modules/get-proto` | `1.0.1` |
| `node_modules/gopd` | `1.2.0` |
| `node_modules/has-symbols` | `1.1.0` |
| `node_modules/hasown` | `2.0.4` |
| `node_modules/http-errors` | `2.0.1` |
| `node_modules/iconv-lite` | `0.4.24` |
| `node_modules/inherits` | `2.0.4` |
| `node_modules/ipaddr.js` | `1.9.1` |
| `node_modules/math-intrinsics` | `1.1.0` |
| `node_modules/media-typer` | `0.3.0` |
| `node_modules/merge-descriptors` | `1.0.3` |
| `node_modules/methods` | `1.1.2` |
| `node_modules/mime` | `1.6.0` |
| `node_modules/mime-db` | `1.52.0` |
| `node_modules/mime-types` | `2.1.35` |
| `node_modules/ms` | `2.0.0` |
| `node_modules/negotiator` | `0.6.3` |
| `node_modules/object-inspect` | `1.13.4` |
| `node_modules/on-finished` | `2.4.1` |
| `node_modules/parseurl` | `1.3.3` |
| `node_modules/path-to-regexp` | `0.1.13` |
| `node_modules/prom-client` | `15.1.3` |
| `node_modules/proxy-addr` | `2.0.8` |
| `node_modules/qs` | `6.16.1` |
| `node_modules/range-parser` | `1.2.1` |
| `node_modules/raw-body` | `2.5.3` |
| `node_modules/safe-buffer` | `5.2.1` |
| `node_modules/safer-buffer` | `2.1.2` |
| `node_modules/send` | `0.19.2` |
| `node_modules/send/node_modules/ms` | `2.1.3` |
| `node_modules/serve-static` | `1.16.3` |
| `node_modules/setprototypeof` | `1.2.0` |
| `node_modules/side-channel` | `1.1.1` |
| `node_modules/side-channel-list` | `1.0.1` |
| `node_modules/side-channel-map` | `1.0.1` |
| `node_modules/side-channel-weakmap` | `1.0.2` |
| `node_modules/statuses` | `2.0.2` |
| `node_modules/tdigest` | `0.1.3` |
| `node_modules/toidentifier` | `1.0.1` |
| `node_modules/type-is` | `1.6.18` |
| `node_modules/unpipe` | `1.0.0` |
| `node_modules/utils-merge` | `1.0.1` |
| `node_modules/vary` | `1.1.2` |

### apps/portal — [`apps/portal/package-lock.json`](../../apps/portal/package-lock.json)

- Lockfile v3; versão do pacote raiz `0.1.0`; **72 entradas**.
- Dependências diretas: `express: ^4.22.3`, `prom-client: ^15.1.3`.

| Caminho do pacote no lock | Versão resolvida |
| --- | --- |
| `node_modules/@opentelemetry/api` | `1.9.1` |
| `node_modules/accepts` | `1.3.8` |
| `node_modules/array-flatten` | `1.1.1` |
| `node_modules/bintrees` | `1.0.2` |
| `node_modules/body-parser` | `1.20.9` |
| `node_modules/bytes` | `3.1.2` |
| `node_modules/call-bind-apply-helpers` | `1.0.2` |
| `node_modules/call-bound` | `1.0.4` |
| `node_modules/content-disposition` | `0.5.4` |
| `node_modules/content-type` | `1.0.5` |
| `node_modules/cookie` | `0.7.2` |
| `node_modules/cookie-signature` | `1.0.7` |
| `node_modules/debug` | `2.6.9` |
| `node_modules/depd` | `2.0.0` |
| `node_modules/destroy` | `1.2.0` |
| `node_modules/dunder-proto` | `1.0.1` |
| `node_modules/ee-first` | `1.1.1` |
| `node_modules/encodeurl` | `2.0.0` |
| `node_modules/es-define-property` | `1.0.1` |
| `node_modules/es-errors` | `1.3.0` |
| `node_modules/es-object-atoms` | `1.1.2` |
| `node_modules/escape-html` | `1.0.3` |
| `node_modules/etag` | `1.8.1` |
| `node_modules/express` | `4.22.3` |
| `node_modules/finalhandler` | `1.3.2` |
| `node_modules/forwarded` | `0.2.0` |
| `node_modules/fresh` | `0.5.2` |
| `node_modules/function-bind` | `1.1.2` |
| `node_modules/get-intrinsic` | `1.3.0` |
| `node_modules/get-proto` | `1.0.1` |
| `node_modules/gopd` | `1.2.0` |
| `node_modules/has-symbols` | `1.1.0` |
| `node_modules/hasown` | `2.0.4` |
| `node_modules/http-errors` | `2.0.1` |
| `node_modules/iconv-lite` | `0.4.24` |
| `node_modules/inherits` | `2.0.4` |
| `node_modules/ipaddr.js` | `1.9.1` |
| `node_modules/math-intrinsics` | `1.1.0` |
| `node_modules/media-typer` | `0.3.0` |
| `node_modules/merge-descriptors` | `1.0.3` |
| `node_modules/methods` | `1.1.2` |
| `node_modules/mime` | `1.6.0` |
| `node_modules/mime-db` | `1.52.0` |
| `node_modules/mime-types` | `2.1.35` |
| `node_modules/ms` | `2.0.0` |
| `node_modules/negotiator` | `0.6.3` |
| `node_modules/object-inspect` | `1.13.4` |
| `node_modules/on-finished` | `2.4.1` |
| `node_modules/parseurl` | `1.3.3` |
| `node_modules/path-to-regexp` | `0.1.13` |
| `node_modules/prom-client` | `15.1.3` |
| `node_modules/proxy-addr` | `2.0.8` |
| `node_modules/qs` | `6.16.1` |
| `node_modules/range-parser` | `1.2.1` |
| `node_modules/raw-body` | `2.5.3` |
| `node_modules/safe-buffer` | `5.2.1` |
| `node_modules/safer-buffer` | `2.1.2` |
| `node_modules/send` | `0.19.2` |
| `node_modules/send/node_modules/ms` | `2.1.3` |
| `node_modules/serve-static` | `1.16.3` |
| `node_modules/setprototypeof` | `1.2.0` |
| `node_modules/side-channel` | `1.1.1` |
| `node_modules/side-channel-list` | `1.0.1` |
| `node_modules/side-channel-map` | `1.0.1` |
| `node_modules/side-channel-weakmap` | `1.0.2` |
| `node_modules/statuses` | `2.0.2` |
| `node_modules/tdigest` | `0.1.3` |
| `node_modules/toidentifier` | `1.0.1` |
| `node_modules/type-is` | `1.6.18` |
| `node_modules/unpipe` | `1.0.0` |
| `node_modules/utils-merge` | `1.0.1` |
| `node_modules/vary` | `1.1.2` |

### apps/mobile — [`apps/mobile/package-lock.json`](../../apps/mobile/package-lock.json)

- Lockfile v3; versão do pacote raiz `0.1.0`; **505 entradas**.
- Dependências diretas: `@expo/metro-runtime: ~58.0.15`, `expo: ~58.0.21`, `expo-dev-client: ~58.0.15`, `expo-secure-store: ~58.0.2`, `expo-status-bar: ~58.0.4`, `react: ^19.3.1`, `react-dom: ^19.3.1`, `react-native: ^0.88.1`, `react-native-nfc-manager: 4.1.0`, `react-native-safe-area-context: ~5.10.1`, `react-native-web: ^0.21.2`.
- Dependências de desenvolvimento: `@expo/cli: ^58.1.17`, `deepmerge: file:vendor/deepmerge`.

| Caminho do pacote no lock | Versão resolvida |
| --- | --- |
| `node_modules/@babel/code-frame` | `7.29.7` |
| `node_modules/@babel/compat-data` | `7.29.7` |
| `node_modules/@babel/core` | `7.29.7` |
| `node_modules/@babel/core/node_modules/semver` | `6.3.1` |
| `node_modules/@babel/generator` | `7.29.14` |
| `node_modules/@babel/helper-annotate-as-pure` | `7.29.7` |
| `node_modules/@babel/helper-compilation-targets` | `7.29.7` |
| `node_modules/@babel/helper-compilation-targets/node_modules/semver` | `6.3.1` |
| `node_modules/@babel/helper-create-class-features-plugin` | `7.29.13` |
| `node_modules/@babel/helper-create-class-features-plugin/node_modules/semver` | `6.3.2` |
| `node_modules/@babel/helper-create-regexp-features-plugin` | `7.29.14` |
| `node_modules/@babel/helper-create-regexp-features-plugin/node_modules/semver` | `6.3.2` |
| `node_modules/@babel/helper-define-polyfill-provider` | `0.6.8` |
| `node_modules/@babel/helper-globals` | `7.29.7` |
| `node_modules/@babel/helper-member-expression-to-functions` | `7.29.14` |
| `node_modules/@babel/helper-module-imports` | `7.29.7` |
| `node_modules/@babel/helper-module-transforms` | `7.29.7` |
| `node_modules/@babel/helper-optimise-call-expression` | `7.29.7` |
| `node_modules/@babel/helper-plugin-utils` | `7.29.7` |
| `node_modules/@babel/helper-remap-async-to-generator` | `7.29.7` |
| `node_modules/@babel/helper-replace-supers` | `7.29.7` |
| `node_modules/@babel/helper-skip-transparent-expression-wrappers` | `7.29.13` |
| `node_modules/@babel/helper-string-parser` | `7.29.14` |
| `node_modules/@babel/helper-validator-identifier` | `7.29.7` |
| `node_modules/@babel/helper-validator-option` | `7.29.7` |
| `node_modules/@babel/helper-wrap-function` | `7.29.14` |
| `node_modules/@babel/helpers` | `7.29.10` |
| `node_modules/@babel/parser` | `7.29.14` |
| `node_modules/@babel/plugin-proposal-decorators` | `7.29.7` |
| `node_modules/@babel/plugin-proposal-export-default-from` | `7.29.7` |
| `node_modules/@babel/plugin-syntax-decorators` | `7.29.7` |
| `node_modules/@babel/plugin-syntax-dynamic-import` | `7.8.3` |
| `node_modules/@babel/plugin-syntax-export-default-from` | `7.29.7` |
| `node_modules/@babel/plugin-syntax-flow` | `7.29.7` |
| `node_modules/@babel/plugin-syntax-jsx` | `7.29.7` |
| `node_modules/@babel/plugin-syntax-nullish-coalescing-operator` | `7.8.3` |
| `node_modules/@babel/plugin-syntax-optional-chaining` | `7.8.3` |
| `node_modules/@babel/plugin-syntax-typescript` | `7.29.7` |
| `node_modules/@babel/plugin-transform-async-generator-functions` | `7.29.7` |
| `node_modules/@babel/plugin-transform-async-to-generator` | `7.29.7` |
| `node_modules/@babel/plugin-transform-block-scoping` | `7.29.13` |
| `node_modules/@babel/plugin-transform-class-properties` | `7.29.7` |
| `node_modules/@babel/plugin-transform-class-static-block` | `7.29.14` |
| `node_modules/@babel/plugin-transform-classes` | `7.29.11` |
| `node_modules/@babel/plugin-transform-destructuring` | `7.29.13` |
| `node_modules/@babel/plugin-transform-export-namespace-from` | `7.29.7` |
| `node_modules/@babel/plugin-transform-flow-strip-types` | `7.29.7` |
| `node_modules/@babel/plugin-transform-for-of` | `7.29.13` |
| `node_modules/@babel/plugin-transform-logical-assignment-operators` | `7.29.7` |
| `node_modules/@babel/plugin-transform-modules-commonjs` | `7.29.7` |
| `node_modules/@babel/plugin-transform-named-capturing-groups-regex` | `7.29.7` |
| `node_modules/@babel/plugin-transform-nullish-coalescing-operator` | `7.29.7` |
| `node_modules/@babel/plugin-transform-object-rest-spread` | `7.29.7` |
| `node_modules/@babel/plugin-transform-optional-catch-binding` | `7.29.7` |
| `node_modules/@babel/plugin-transform-optional-chaining` | `7.29.7` |
| `node_modules/@babel/plugin-transform-parameters` | `7.29.7` |
| `node_modules/@babel/plugin-transform-private-methods` | `7.29.7` |
| `node_modules/@babel/plugin-transform-private-property-in-object` | `7.29.7` |
| `node_modules/@babel/plugin-transform-react-display-name` | `7.29.7` |
| `node_modules/@babel/plugin-transform-react-jsx` | `7.29.7` |
| `node_modules/@babel/plugin-transform-react-jsx-development` | `7.29.7` |
| `node_modules/@babel/plugin-transform-react-pure-annotations` | `7.29.7` |
| `node_modules/@babel/plugin-transform-runtime` | `7.29.7` |
| `node_modules/@babel/plugin-transform-runtime/node_modules/semver` | `6.3.2` |
| `node_modules/@babel/plugin-transform-typescript` | `7.29.9` |
| `node_modules/@babel/plugin-transform-unicode-regex` | `7.29.7` |
| `node_modules/@babel/preset-typescript` | `7.29.7` |
| `node_modules/@babel/runtime` | `7.29.10` |
| `node_modules/@babel/template` | `7.29.7` |
| `node_modules/@babel/traverse` | `7.29.14` |
| `node_modules/@babel/types` | `7.29.14` |
| `node_modules/@expo/cli` | `58.1.20` |
| `node_modules/@expo/cli/node_modules/@expo/ws-tunnel` | `2.0.1` |
| `node_modules/@expo/cli/node_modules/accepts` | `1.3.8` |
| `node_modules/@expo/cli/node_modules/mime-db` | `1.52.0` |
| `node_modules/@expo/cli/node_modules/mime-types` | `2.1.35` |
| `node_modules/@expo/cli/node_modules/negotiator` | `0.6.3` |
| `node_modules/@expo/cli/node_modules/ws` | `8.22.0` |
| `node_modules/@expo/code-signing-certificates` | `0.0.7` |
| `node_modules/@expo/config` | `58.0.12` |
| `node_modules/@expo/config-plugins` | `58.0.13` |
| `node_modules/@expo/config-types` | `58.0.3` |
| `node_modules/@expo/devcert` | `1.2.2` |
| `node_modules/@expo/devcert/node_modules/debug` | `3.2.7` |
| `node_modules/@expo/devtools` | `58.0.2` |
| `node_modules/@expo/dom-webview` | `58.0.2` |
| `node_modules/@expo/env` | `2.6.0` |
| `node_modules/@expo/fingerprint` | `0.21.10` |
| `node_modules/@expo/image-utils` | `0.12.7` |
| `node_modules/@expo/inline-modules` | `0.2.10` |
| `node_modules/@expo/json-file` | `11.2.1` |
| `node_modules/@expo/local-build-cache-provider` | `58.0.12` |
| `node_modules/@expo/log-box` | `58.0.15` |
| `node_modules/@expo/log-box-utils` | `58.0.2` |
| `node_modules/@expo/metro` | `58.0.0` |
| `node_modules/@expo/metro-config` | `58.0.22` |
| `node_modules/@expo/metro-file-map` | `58.0.6` |
| `node_modules/@expo/metro-runtime` | `58.0.17` |
| `node_modules/@expo/modules-macros-linux-arm64` | `0.33.0` |
| `node_modules/@expo/modules-macros-linux-x64` | `0.33.0` |
| `node_modules/@expo/modules-macros-win32-arm64` | `0.33.0` |
| `node_modules/@expo/modules-macros-win32-x64` | `0.33.0` |
| `node_modules/@expo/osascript` | `2.8.1` |
| `node_modules/@expo/package-manager` | `1.14.2` |
| `node_modules/@expo/platforms` | `58.0.1` |
| `node_modules/@expo/plist` | `0.10.2` |
| `node_modules/@expo/prebuild-config` | `58.0.20` |
| `node_modules/@expo/require-utils` | `58.0.6` |
| `node_modules/@expo/router-server` | `58.0.22` |
| `node_modules/@expo/schema-utils` | `58.0.3` |
| `node_modules/@expo/sdk-runtime-versions` | `1.0.1` |
| `node_modules/@expo/spawn-async` | `1.8.0` |
| `node_modules/@expo/sudo-prompt` | `9.3.2` |
| `node_modules/@expo/xcpretty` | `4.4.7` |
| `node_modules/@isaacs/nonrecursive-glob-match` | `1.1.0` |
| `node_modules/@isaacs/ttlcache` | `1.4.1` |
| `node_modules/@jest/schemas` | `29.6.3` |
| `node_modules/@jest/types` | `29.6.3` |
| `node_modules/@jridgewell/gen-mapping` | `0.3.13` |
| `node_modules/@jridgewell/remapping` | `2.3.5` |
| `node_modules/@jridgewell/resolve-uri` | `3.1.2` |
| `node_modules/@jridgewell/source-map` | `0.3.11` |
| `node_modules/@jridgewell/sourcemap-codec` | `1.6.0` |
| `node_modules/@jridgewell/trace-mapping` | `0.3.31` |
| `node_modules/@noxcturnal/noxcturnal-darwin-arm64` | `0.1.11` |
| `node_modules/@noxcturnal/noxcturnal-darwin-x64` | `0.1.11` |
| `node_modules/@noxcturnal/noxcturnal-linux-arm64-gnu` | `0.1.11` |
| `node_modules/@noxcturnal/noxcturnal-linux-arm64-musl` | `0.1.11` |
| `node_modules/@noxcturnal/noxcturnal-linux-x64-gnu` | `0.1.11` |
| `node_modules/@noxcturnal/noxcturnal-linux-x64-musl` | `0.1.11` |
| `node_modules/@noxcturnal/noxcturnal-win32-arm64-msvc` | `0.1.11` |
| `node_modules/@noxcturnal/noxcturnal-win32-x64-msvc` | `0.1.11` |
| `node_modules/@oxc-project/types` | `0.154.0` |
| `node_modules/@react-native/asset-utils` | `0.88.1` |
| `node_modules/@react-native/babel-plugin-codegen` | `0.88.1` |
| `node_modules/@react-native/codegen` | `0.88.1` |
| `node_modules/@react-native/community-cli-plugin` | `0.88.1` |
| `node_modules/@react-native/community-cli-plugin/node_modules/commander` | `12.1.0` |
| `node_modules/@react-native/debugger-frontend` | `0.88.1` |
| `node_modules/@react-native/debugger-shell` | `0.88.1` |
| `node_modules/@react-native/dev-middleware` | `0.88.1` |
| `node_modules/@react-native/gradle-plugin` | `0.88.1` |
| `node_modules/@react-native/js-polyfills` | `0.88.1` |
| `node_modules/@react-native/normalize-colors` | `0.88.1` |
| `node_modules/@react-native/virtualized-lists` | `0.88.1` |
| `node_modules/@sinclair/typebox` | `0.27.12` |
| `node_modules/@types/istanbul-lib-coverage` | `2.0.6` |
| `node_modules/@types/istanbul-lib-report` | `3.0.3` |
| `node_modules/@types/istanbul-reports` | `3.0.4` |
| `node_modules/@types/node` | `26.6.6` |
| `node_modules/@types/yargs` | `17.0.35` |
| `node_modules/@types/yargs-parser` | `21.0.3` |
| `node_modules/@ungap/structured-clone` | `1.4.0` |
| `node_modules/@xmldom/xmldom` | `0.8.15` |
| `node_modules/2g` | `1.0.1` |
| `node_modules/accepts` | `2.0.0` |
| `node_modules/acorn` | `8.19.0` |
| `node_modules/agent-base` | `7.1.4` |
| `node_modules/agent-cli-detector` | `0.1.7` |
| `node_modules/anser` | `1.4.10` |
| `node_modules/ansi-escapes` | `4.3.2` |
| `node_modules/ansi-escapes/node_modules/type-fest` | `0.21.3` |
| `node_modules/ansi-regex` | `5.0.1` |
| `node_modules/ansi-styles` | `4.3.0` |
| `node_modules/arg` | `5.0.2` |
| `node_modules/argparse` | `2.0.1` |
| `node_modules/asap` | `2.0.6` |
| `node_modules/babel-plugin-polyfill-corejs2` | `0.4.17` |
| `node_modules/babel-plugin-polyfill-corejs2/node_modules/semver` | `6.3.2` |
| `node_modules/babel-plugin-polyfill-corejs3` | `0.13.0` |
| `node_modules/babel-plugin-polyfill-regenerator` | `0.6.8` |
| `node_modules/babel-plugin-react-compiler` | `1.0.0` |
| `node_modules/babel-plugin-react-native-web` | `0.21.4` |
| `node_modules/babel-plugin-syntax-hermes-parser` | `0.36.1` |
| `node_modules/babel-plugin-transform-flow-enums` | `0.0.2` |
| `node_modules/babel-preset-expo` | `58.0.25` |
| `node_modules/balanced-match` | `4.0.4` |
| `node_modules/base64-js` | `1.5.1` |
| `node_modules/baseline-browser-mapping` | `2.11.34` |
| `node_modules/big-integer` | `1.6.52` |
| `node_modules/bplist-creator` | `0.1.0` |
| `node_modules/bplist-parser` | `0.3.1` |
| `node_modules/brace-expansion` | `5.0.13` |
| `node_modules/braces` | `3.0.3` |
| `node_modules/browserslist` | `4.29.5` |
| `node_modules/bser` | `2.1.2` |
| `node_modules/buffer-from` | `1.1.2` |
| `node_modules/bytes` | `3.1.2` |
| `node_modules/camelcase` | `6.3.0` |
| `node_modules/caniuse-lite` | `1.0.30001820` |
| `node_modules/chalk` | `4.1.2` |
| `node_modules/ci-info` | `3.9.0` |
| `node_modules/cli-cursor` | `2.1.0` |
| `node_modules/cli-spinners` | `2.9.2` |
| `node_modules/cliui` | `8.0.1` |
| `node_modules/clone` | `1.0.4` |
| `node_modules/color-convert` | `2.0.1` |
| `node_modules/color-name` | `1.1.4` |
| `node_modules/commander` | `7.2.0` |
| `node_modules/compressible` | `2.0.18` |
| `node_modules/compression` | `1.8.2` |
| `node_modules/compression/node_modules/debug` | `2.6.9` |
| `node_modules/compression/node_modules/ms` | `2.0.0` |
| `node_modules/compression/node_modules/negotiator` | `0.6.4` |
| `node_modules/connect` | `3.7.0` |
| `node_modules/connect/node_modules/debug` | `2.6.9` |
| `node_modules/connect/node_modules/ms` | `2.0.0` |
| `node_modules/content-type` | `2.1.0` |
| `node_modules/convert-source-map` | `2.0.0` |
| `node_modules/core-js-compat` | `3.51.0` |
| `node_modules/cross-fetch` | `3.2.0` |
| `node_modules/cross-spawn` | `7.0.6` |
| `node_modules/css-in-js-utils` | `3.1.0` |
| `node_modules/debug` | `4.4.3` |
| `node_modules/deepmerge` | `sem version (pacote local/link)` |
| `node_modules/defaults` | `1.0.4` |
| `node_modules/define-lazy-prop` | `2.0.0` |
| `node_modules/depd` | `2.0.0` |
| `node_modules/destroy` | `1.2.0` |
| `node_modules/detect-libc` | `2.1.2` |
| `node_modules/dnssd-advertise` | `1.1.6` |
| `node_modules/ee-first` | `1.1.1` |
| `node_modules/electron-to-chromium` | `1.5.467` |
| `node_modules/emoji-regex` | `8.0.0` |
| `node_modules/encodeurl` | `1.0.2` |
| `node_modules/error-stack-parser` | `2.1.4` |
| `node_modules/es-errors` | `1.3.0` |
| `node_modules/escalade` | `3.2.0` |
| `node_modules/escape-html` | `1.0.3` |
| `node_modules/escape-string-regexp` | `1.0.5` |
| `node_modules/etag` | `1.8.1` |
| `node_modules/expo` | `58.0.25` |
| `node_modules/expo-asset` | `58.0.21` |
| `node_modules/expo-constants` | `58.0.16` |
| `node_modules/expo-dev-client` | `58.0.17` |
| `node_modules/expo-dev-launcher` | `58.0.17` |
| `node_modules/expo-dev-menu` | `58.0.12` |
| `node_modules/expo-dev-menu-interface` | `58.0.1` |
| `node_modules/expo-file-system` | `58.0.13` |
| `node_modules/expo-font` | `58.0.12` |
| `node_modules/expo-json-utils` | `58.0.1` |
| `node_modules/expo-keep-awake` | `58.0.4` |
| `node_modules/expo-manifests` | `58.0.1` |
| `node_modules/expo-modules-autolinking` | `58.1.0` |
| `node_modules/expo-modules-cli` | `0.5.0` |
| `node_modules/expo-modules-core` | `58.1.0` |
| `node_modules/expo-modules-jsi` | `58.0.23` |
| `node_modules/expo-modules-macros` | `0.33.0` |
| `node_modules/expo-secure-store` | `58.0.2` |
| `node_modules/expo-server` | `58.1.0` |
| `node_modules/expo-status-bar` | `58.0.4` |
| `node_modules/expo-updates-interface` | `58.0.1` |
| `node_modules/exponential-backoff` | `3.1.3` |
| `node_modules/fb-dotslash` | `0.5.8` |
| `node_modules/fb-watchman` | `2.0.4` |
| `node_modules/fbjs` | `3.0.5` |
| `node_modules/fbjs-css-vars` | `1.0.2` |
| `node_modules/fbjs/node_modules/promise` | `7.3.1` |
| `node_modules/fdir` | `6.5.0` |
| `node_modules/fetch-nodeshim` | `0.4.10` |
| `node_modules/fill-range` | `7.1.1` |
| `node_modules/finalhandler` | `1.1.2` |
| `node_modules/finalhandler/node_modules/debug` | `2.6.9` |
| `node_modules/finalhandler/node_modules/ms` | `2.0.0` |
| `node_modules/flow-enums-runtime` | `0.0.6` |
| `node_modules/flow-estree` | `0.327.0` |
| `node_modules/flow-parser` | `0.327.0` |
| `node_modules/fresh` | `0.5.2` |
| `node_modules/function-bind` | `1.1.2` |
| `node_modules/gensync` | `1.0.0-beta.2` |
| `node_modules/get-caller-file` | `2.0.5` |
| `node_modules/graceful-fs` | `4.2.11` |
| `node_modules/has-flag` | `4.0.0` |
| `node_modules/hasown` | `2.0.4` |
| `node_modules/hermes-compiler` | `260318099.0.5` |
| `node_modules/hermes-estree` | `0.36.1` |
| `node_modules/hermes-parser` | `0.36.1` |
| `node_modules/hosted-git-info` | `7.0.2` |
| `node_modules/hosted-git-info/node_modules/lru-cache` | `10.4.3` |
| `node_modules/http-errors` | `2.0.1` |
| `node_modules/http-errors/node_modules/statuses` | `2.0.2` |
| `node_modules/https-proxy-agent` | `7.0.6` |
| `node_modules/hyphenate-style-name` | `1.1.0` |
| `node_modules/ignore` | `5.3.2` |
| `node_modules/inherits` | `2.0.4` |
| `node_modules/inline-style-prefixer` | `7.0.1` |
| `node_modules/invariant` | `2.2.4` |
| `node_modules/is-core-module` | `2.18.0` |
| `node_modules/is-docker` | `2.2.1` |
| `node_modules/is-fullwidth-code-point` | `3.0.0` |
| `node_modules/is-mergeable-object` | `1.1.1` |
| `node_modules/is-number` | `7.0.0` |
| `node_modules/is-wsl` | `2.2.0` |
| `node_modules/isexe` | `2.0.0` |
| `node_modules/jest-get-type` | `29.6.3` |
| `node_modules/jest-util` | `29.7.0` |
| `node_modules/jest-util/node_modules/picomatch` | `2.3.2` |
| `node_modules/jest-validate` | `29.7.0` |
| `node_modules/jest-worker` | `29.7.0` |
| `node_modules/jest-worker/node_modules/supports-color` | `8.1.1` |
| `node_modules/jimp-compact` | `0.16.1` |
| `node_modules/js-tokens` | `4.0.0` |
| `node_modules/js-yaml` | `4.3.2` |
| `node_modules/jsc-safe-url` | `0.2.4` |
| `node_modules/jsesc` | `3.1.0` |
| `node_modules/json5` | `2.2.3` |
| `node_modules/kleur` | `3.0.3` |
| `node_modules/lan-network` | `0.2.1` |
| `node_modules/leven` | `3.1.0` |
| `node_modules/lightningcss` | `1.33.0` |
| `node_modules/lightningcss-android-arm64` | `1.33.0` |
| `node_modules/lightningcss-darwin-arm64` | `1.33.0` |
| `node_modules/lightningcss-darwin-x64` | `1.33.0` |
| `node_modules/lightningcss-freebsd-x64` | `1.33.0` |
| `node_modules/lightningcss-linux-arm-gnueabihf` | `1.33.0` |
| `node_modules/lightningcss-linux-arm64-gnu` | `1.33.0` |
| `node_modules/lightningcss-linux-arm64-musl` | `1.33.0` |
| `node_modules/lightningcss-linux-x64-gnu` | `1.33.0` |
| `node_modules/lightningcss-linux-x64-musl` | `1.33.0` |
| `node_modules/lightningcss-win32-arm64-msvc` | `1.33.0` |
| `node_modules/lightningcss-win32-x64-msvc` | `1.33.0` |
| `node_modules/lodash.debounce` | `4.0.8` |
| `node_modules/lodash.throttle` | `4.1.1` |
| `node_modules/log-symbols` | `2.2.0` |
| `node_modules/log-symbols/node_modules/ansi-styles` | `3.2.1` |
| `node_modules/log-symbols/node_modules/chalk` | `2.4.2` |
| `node_modules/log-symbols/node_modules/color-convert` | `1.9.3` |
| `node_modules/log-symbols/node_modules/color-name` | `1.1.3` |
| `node_modules/log-symbols/node_modules/has-flag` | `3.0.0` |
| `node_modules/log-symbols/node_modules/supports-color` | `5.5.0` |
| `node_modules/loose-envify` | `1.4.0` |
| `node_modules/lru-cache` | `5.1.1` |
| `node_modules/makeerror` | `1.0.12` |
| `node_modules/memoize-one` | `5.2.1` |
| `node_modules/merge-stream` | `2.0.0` |
| `node_modules/metro` | `0.87.1` |
| `node_modules/metro-babel-transformer` | `0.87.1` |
| `node_modules/metro-babel-transformer/node_modules/flow-estree` | `0.331.0` |
| `node_modules/metro-babel-transformer/node_modules/flow-parser` | `0.331.0` |
| `node_modules/metro-cache` | `0.87.1` |
| `node_modules/metro-cache-key` | `0.87.1` |
| `node_modules/metro-config` | `0.87.1` |
| `node_modules/metro-core` | `0.87.1` |
| `node_modules/metro-file-map` | `0.87.1` |
| `node_modules/metro-minify-terser` | `0.87.1` |
| `node_modules/metro-resolver` | `0.87.1` |
| `node_modules/metro-runtime` | `0.87.1` |
| `node_modules/metro-source-map` | `0.87.1` |
| `node_modules/metro-symbolicate` | `0.87.1` |
| `node_modules/metro-transform-plugins` | `0.87.1` |
| `node_modules/metro-transform-worker` | `0.87.1` |
| `node_modules/metro/node_modules/flow-estree` | `0.331.0` |
| `node_modules/metro/node_modules/flow-parser` | `0.331.0` |
| `node_modules/micromatch` | `4.0.8` |
| `node_modules/micromatch/node_modules/picomatch` | `2.3.2` |
| `node_modules/mime` | `1.6.0` |
| `node_modules/mime-db` | `1.54.0` |
| `node_modules/mime-types` | `3.0.2` |
| `node_modules/mimic-fn` | `1.2.0` |
| `node_modules/minimatch` | `11.0.8` |
| `node_modules/ms` | `2.1.3` |
| `node_modules/multitars` | `1.0.2` |
| `node_modules/nanoid` | `3.3.20` |
| `node_modules/negotiator` | `1.1.0` |
| `node_modules/node-fetch` | `2.7.0` |
| `node_modules/node-forge` | `1.4.3` |
| `node_modules/node-int64` | `0.4.0` |
| `node_modules/node-releases` | `2.0.61` |
| `node_modules/noxcturnal` | `0.1.11` |
| `node_modules/npm-package-arg` | `11.0.3` |
| `node_modules/nullthrows` | `1.1.1` |
| `node_modules/ob1` | `0.87.1` |
| `node_modules/object-assign` | `4.1.1` |
| `node_modules/on-finished` | `2.3.0` |
| `node_modules/on-headers` | `1.1.0` |
| `node_modules/onetime` | `2.0.1` |
| `node_modules/open` | `8.4.2` |
| `node_modules/ora` | `3.4.0` |
| `node_modules/ora/node_modules/ansi-regex` | `4.1.1` |
| `node_modules/ora/node_modules/ansi-styles` | `3.2.1` |
| `node_modules/ora/node_modules/chalk` | `2.4.2` |
| `node_modules/ora/node_modules/color-convert` | `1.9.3` |
| `node_modules/ora/node_modules/color-name` | `1.1.3` |
| `node_modules/ora/node_modules/has-flag` | `3.0.0` |
| `node_modules/ora/node_modules/strip-ansi` | `5.2.0` |
| `node_modules/ora/node_modules/supports-color` | `5.5.0` |
| `node_modules/parse-png` | `2.1.0` |
| `node_modules/parseurl` | `1.3.3` |
| `node_modules/path-key` | `3.1.1` |
| `node_modules/path-parse` | `1.0.7` |
| `node_modules/picocolors` | `1.1.1` |
| `node_modules/picomatch` | `4.0.7` |
| `node_modules/plist` | `3.1.1` |
| `node_modules/plist/node_modules/@xmldom/xmldom` | `0.9.12` |
| `node_modules/pngjs` | `3.4.0` |
| `node_modules/postcss` | `8.5.32` |
| `node_modules/postcss-value-parser` | `4.2.0` |
| `node_modules/pretty-format` | `29.7.0` |
| `node_modules/pretty-format/node_modules/ansi-styles` | `5.2.0` |
| `node_modules/proc-log` | `4.2.0` |
| `node_modules/progress` | `2.0.3` |
| `node_modules/promise` | `8.3.0` |
| `node_modules/prompts` | `2.4.2` |
| `node_modules/range-parser` | `1.2.1` |
| `node_modules/react` | `19.3.1` |
| `node_modules/react-devtools-core` | `6.1.5` |
| `node_modules/react-dom` | `19.3.1` |
| `node_modules/react-is` | `18.3.1` |
| `node_modules/react-native` | `0.88.1` |
| `node_modules/react-native-nfc-manager` | `4.1.0` |
| `node_modules/react-native-safe-area-context` | `5.10.1` |
| `node_modules/react-native-web` | `0.21.4` |
| `node_modules/react-native-web/node_modules/@react-native/normalize-colors` | `0.74.89` |
| `node_modules/react-native-web/node_modules/memoize-one` | `6.0.0` |
| `node_modules/react-refresh` | `0.14.2` |
| `node_modules/regenerate` | `1.5.0` |
| `node_modules/regenerate-unicode-properties` | `10.3.0` |
| `node_modules/regenerator-runtime` | `0.13.11` |
| `node_modules/regexpu-core` | `6.5.4` |
| `node_modules/regjsgen` | `0.8.0` |
| `node_modules/regjsparser` | `0.14.1` |
| `node_modules/require-directory` | `2.1.1` |
| `node_modules/resolve` | `1.22.14` |
| `node_modules/resolve-from` | `5.0.0` |
| `node_modules/resolve-workspace-root` | `2.0.1` |
| `node_modules/restore-cursor` | `2.0.0` |
| `node_modules/safe-buffer` | `5.2.1` |
| `node_modules/sandbox-cli-detector` | `0.2.0` |
| `node_modules/sax` | `1.6.1` |
| `node_modules/scheduler` | `0.28.0` |
| `node_modules/semver` | `7.8.5` |
| `node_modules/send` | `0.19.2` |
| `node_modules/send/node_modules/debug` | `2.6.9` |
| `node_modules/send/node_modules/debug/node_modules/ms` | `2.0.0` |
| `node_modules/send/node_modules/encodeurl` | `2.0.1` |
| `node_modules/send/node_modules/on-finished` | `2.4.2` |
| `node_modules/send/node_modules/statuses` | `2.0.2` |
| `node_modules/serialize-error` | `2.1.0` |
| `node_modules/serve-static` | `1.16.3` |
| `node_modules/serve-static/node_modules/encodeurl` | `2.0.1` |
| `node_modules/setimmediate` | `1.0.5` |
| `node_modules/setprototypeof` | `1.2.0` |
| `node_modules/shebang-command` | `2.0.0` |
| `node_modules/shebang-regex` | `3.0.0` |
| `node_modules/shell-quote` | `1.12.0` |
| `node_modules/signal-exit` | `3.0.7` |
| `node_modules/simple-plist` | `1.3.1` |
| `node_modules/sisteransi` | `1.0.5` |
| `node_modules/slugify` | `1.6.9` |
| `node_modules/source-map` | `0.5.7` |
| `node_modules/source-map-js` | `1.2.2` |
| `node_modules/source-map-support` | `0.5.21` |
| `node_modules/source-map-support/node_modules/source-map` | `0.6.1` |
| `node_modules/stackframe` | `1.3.4` |
| `node_modules/stacktrace-parser` | `0.1.11` |
| `node_modules/statuses` | `1.5.0` |
| `node_modules/stream-buffers` | `2.2.0` |
| `node_modules/string-width` | `4.2.3` |
| `node_modules/strip-ansi` | `6.0.1` |
| `node_modules/structured-headers` | `0.4.1` |
| `node_modules/styleq` | `0.1.3` |
| `node_modules/supports-color` | `7.2.0` |
| `node_modules/supports-hyperlinks` | `2.3.0` |
| `node_modules/supports-preserve-symlinks-flag` | `1.0.0` |
| `node_modules/terminal-link` | `2.1.1` |
| `node_modules/terser` | `5.51.2` |
| `node_modules/terser/node_modules/commander` | `2.20.3` |
| `node_modules/throat` | `5.0.0` |
| `node_modules/tinyglobby` | `0.2.17` |
| `node_modules/tmpl` | `1.0.5` |
| `node_modules/to-regex-range` | `5.0.1` |
| `node_modules/toidentifier` | `1.0.1` |
| `node_modules/toqr` | `0.1.1` |
| `node_modules/tr46` | `0.0.3` |
| `node_modules/type-fest` | `0.7.1` |
| `node_modules/ua-parser-js` | `1.0.41` |
| `node_modules/undici-types` | `8.9.0` |
| `node_modules/unicode-canonical-property-names-ecmascript` | `2.0.1` |
| `node_modules/unicode-match-property-ecmascript` | `2.0.0` |
| `node_modules/unicode-match-property-value-ecmascript` | `2.2.1` |
| `node_modules/unicode-property-aliases-ecmascript` | `2.2.0` |
| `node_modules/unpipe` | `1.0.0` |
| `node_modules/update-browserslist-db` | `1.3.4` |
| `node_modules/utils-merge` | `1.0.1` |
| `node_modules/validate-npm-package-name` | `5.0.1` |
| `node_modules/vary` | `1.1.2` |
| `node_modules/vlq` | `1.0.1` |
| `node_modules/walker` | `1.0.8` |
| `node_modules/wcwidth` | `1.0.1` |
| `node_modules/webidl-conversions` | `3.0.1` |
| `node_modules/whatwg-fetch` | `3.6.20` |
| `node_modules/whatwg-url` | `5.0.0` |
| `node_modules/whatwg-url-minimum` | `0.2.0` |
| `node_modules/which` | `2.0.2` |
| `node_modules/wrap-ansi` | `7.0.0` |
| `node_modules/ws` | `7.5.13` |
| `node_modules/xcode` | `4.0.0` |
| `node_modules/xml2js` | `0.6.0` |
| `node_modules/xml2js/node_modules/xmlbuilder` | `11.0.1` |
| `node_modules/xmlbuilder` | `15.1.1` |
| `node_modules/y18n` | `5.0.8` |
| `node_modules/yallist` | `3.1.1` |
| `node_modules/yargs` | `17.7.3` |
| `node_modules/yargs-parser` | `21.1.1` |
| `vendor/deepmerge` | `4.3.2-cj.1` |

### apps/autoscaler — [`apps/autoscaler/package-lock.json`](../../apps/autoscaler/package-lock.json)

- Lockfile v3; versão do pacote raiz `0.1.0`; **0 entradas**.
- Dependências diretas: nenhuma.

| Caminho do pacote no lock | Versão resolvida |
| --- | --- |

### apps/load-generator — [`apps/load-generator/package-lock.json`](../../apps/load-generator/package-lock.json)

- Lockfile v3; versão do pacote raiz `0.1.0`; **0 entradas**.
- Dependências diretas: nenhuma.

| Caminho do pacote no lock | Versão resolvida |
| --- | --- |

**Cobertura npm:** 649 entradas diretas/transitivas listadas nos cinco lockfiles; arquivos de vendorização e pacotes do SO das imagens são rastreados separadamente no inventário de arquivos.

## 5. Ferramentas CI e atualização

- GitHub Actions usados no workflow: `actions/checkout@v7`, `actions/setup-python@v7`.
- A CI explicita Python `3.12`, `ruff==0.17.3` e `pytest==9.2.0`; consulte [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml).
- Dependabot atualiza semanalmente pacotes npm do mobile, pip de cada serviço backend e GitHub Actions; consulte [`.github/dependabot.yml`](../../.github/dependabot.yml).
- MITRE ATT&CK Enterprise tem dataset declarado **19.2 / STIX 2.1** em [`monitoring/mitre/data/version.txt`](../../monitoring/mitre/data/version.txt); não é versão de serviço Docker.

## 6. Atualização e validação de versões

1. Versionamento **declarado**: imagens `image:`/Dockerfiles, `requirements.txt`, `package.json` e `package-lock.json`; versões de instalação devem ser verificadas separadamente em runtime.
2. Para cada build: `docker image inspect` para `RepoDigests`; `docker compose config --images` para nomes; `npm ls --all` e `python -m pip freeze` **dentro das imagens**; `docker compose version` e `docker --version` no host.
3. Não inferir patch de tags móveis, versões transitivas Python nem success da CI apenas pelo YAML.
4. Não expor dados do `infra/.env` nem importar chaves privadas do host para documentação.
