# CJ-PROJECT — inventário integral de arquivos da `main`

> Gerado a partir da resposta da API Git Trees para `main`, em 16/11/2026; inventário atualizado depois da publicação dos novos guias. **Snapshot de árvore:** `ce4d0e66bcef40b28009244ab5ade9391daa9ff5`. `330` arquivos (blobs) e `75` diretórios; resposta truncada: **não**.
>
> **Limite:** este é o *mapa exaustivo dos arquivos versionados nesta captura*; a classificação do papel de arquivos periféricos usa caminhos/extensões e **não prova execução nem leitura linha a linha de todos os arquivos**. Configurações operacionais e versões declaradas estão detalhadas no [Mapa completo de componentes](MAPA_COMPONENTES_CONFIGURACOES_MAIN.md) e no [Catálogo de versões](VERSOES_DEPENDENCIAS_MAIN.md). Os arquivos de evidências/saídas não significam serviços habilitados.

## Como ler

- **Tamanho** é o tamanho do blob informado pelo Git, não o volume em disco/runtime.
- **SHA** é o identificador do blob do arquivo no snapshot; serve para rastrear revisões. O inventário deve ser regenerado quando a `main` mudar.
- **Aplicado** significa explicitamente referenciado por Compose/entrypoint/config/testes; arquivos em pastas de legado, templates, output e K8s podem não ser executados. Consulte o mapa para distinções.
- `infra/.env`, arquivos de CA/chaves e dados de volumes são **locais e ignorados pelo Git**, portanto não aparecem aqui.

## Cobertura por categoria

| Área | Arquivos |
| --- | ---: |
| 01 · GitHub Actions e dependências | 2 |
| 02 · Backend FastAPI e biblioteca comum | 129 |
| 03 · Frontend web | 39 |
| 04 · Portal histórico/inativo | 8 |
| 05 · Aplicativo Expo/React Native | 30 |
| 06 · Rede HTTP e proxy TLS | 4 |
| 07 · Auto scaling e carga sintética | 9 |
| 08 · Compose e banco de dados | 10 |
| 09 · Logs e retenção | 2 |
| 10 · MITRE ATT&CK e correlação | 14 |
| 11 · Zabbix | 4 |
| 12 · Grafana e dashboards | 6 |
| 13 · Prometheus / alertas e observabilidade | 5 |
| 14 · Kubernetes de referência | 8 |
| 15 · Scripts operacionais e de teste | 22 |
| 16 · Documentação e diagramas | 33 |
| 17 · Arquivos de raiz, segurança e evidências | 5 |
| **Total** | **330** |

## 01 · GitHub Actions e dependências

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`.github/dependabot.yml`](../.github/dependabot.yml) | Política semanal de atualização de dependências | 811 | `9aac9d15646e` |
| [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) | Pipeline CI declarada (build, lint, testes e segurança) | 27309 | `b39ebe27f4e7` |

## 02 · Backend FastAPI e biblioteca comum

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`apps/backend/.dockerignore`](../apps/backend/.dockerignore) | Recurso do projeto (consulte o arquivo fonte) | 191 | `b221b2d60103` |
| [`apps/backend/Dockerfile.test`](../apps/backend/Dockerfile.test) | Imagem Docker: base, build, usuário e inicialização | 787 | `6b4f7b6b7120` |
| [`apps/backend/README.md`](../apps/backend/README.md) | Documentação do componente | 47410 | `1c4ebd657306` |
| [`apps/backend/accounts-api/Dockerfile`](../apps/backend/accounts-api/Dockerfile) | Imagem Docker: base, build, usuário e inicialização | 968 | `9e130d41bf45` |
| [`apps/backend/accounts-api/accounts_api/__init__.py`](../apps/backend/accounts-api/accounts_api/__init__.py) | Módulo FastAPI do serviço: __init__ | 112 | `682c39ae9685` |
| [`apps/backend/accounts-api/accounts_api/__main__.py`](../apps/backend/accounts-api/accounts_api/__main__.py) | Módulo FastAPI do serviço: __main__ | 253 | `fec560ca6530` |
| [`apps/backend/accounts-api/accounts_api/admin.py`](../apps/backend/accounts-api/accounts_api/admin.py) | Módulo FastAPI do serviço: admin | 18207 | `0cdb681dcb60` |
| [`apps/backend/accounts-api/accounts_api/banking_extras.py`](../apps/backend/accounts-api/accounts_api/banking_extras.py) | Módulo FastAPI do serviço: banking_extras | 33144 | `208a9bd7358a` |
| [`apps/backend/accounts-api/accounts_api/cards.py`](../apps/backend/accounts-api/accounts_api/cards.py) | Módulo FastAPI do serviço: cards | 2224 | `a5ff976e4380` |
| [`apps/backend/accounts-api/accounts_api/domain.py`](../apps/backend/accounts-api/accounts_api/domain.py) | Módulo FastAPI do serviço: domain | 1854 | `cff1ac9b0b73` |
| [`apps/backend/accounts-api/accounts_api/main.py`](../apps/backend/accounts-api/accounts_api/main.py) | Módulo FastAPI do serviço: main | 3126 | `2110f26c9259` |
| [`apps/backend/accounts-api/accounts_api/metrics.py`](../apps/backend/accounts-api/accounts_api/metrics.py) | Módulo FastAPI do serviço: metrics | 544 | `bf585c5cfa56` |
| [`apps/backend/accounts-api/accounts_api/models.py`](../apps/backend/accounts-api/accounts_api/models.py) | Módulo FastAPI do serviço: models | 3690 | `ced0c0c75568` |
| [`apps/backend/accounts-api/accounts_api/params.py`](../apps/backend/accounts-api/accounts_api/params.py) | Módulo FastAPI do serviço: params | 1887 | `eb7c26ed3915` |
| [`apps/backend/accounts-api/accounts_api/payloads.py`](../apps/backend/accounts-api/accounts_api/payloads.py) | Módulo FastAPI do serviço: payloads | 1681 | `79fd49efeee2` |
| [`apps/backend/accounts-api/accounts_api/pix.py`](../apps/backend/accounts-api/accounts_api/pix.py) | Módulo FastAPI do serviço: pix | 5204 | `c4e1946d09e4` |
| [`apps/backend/accounts-api/accounts_api/ports.py`](../apps/backend/accounts-api/accounts_api/ports.py) | Módulo FastAPI do serviço: ports | 3424 | `a576b6b43adb` |
| [`apps/backend/accounts-api/accounts_api/presenters.py`](../apps/backend/accounts-api/accounts_api/presenters.py) | Módulo FastAPI do serviço: presenters | 3380 | `4726ef24fac8` |
| [`apps/backend/accounts-api/accounts_api/repositories.py`](../apps/backend/accounts-api/accounts_api/repositories.py) | Módulo FastAPI do serviço: repositories | 16006 | `ba31481d4ac2` |
| [`apps/backend/accounts-api/accounts_api/routes.py`](../apps/backend/accounts-api/accounts_api/routes.py) | Módulo FastAPI do serviço: routes | 9300 | `fa46cb086be1` |
| [`apps/backend/accounts-api/accounts_api/services.py`](../apps/backend/accounts-api/accounts_api/services.py) | Módulo FastAPI do serviço: services | 12960 | `55cfdb5e167f` |
| [`apps/backend/accounts-api/accounts_api/settings.py`](../apps/backend/accounts-api/accounts_api/settings.py) | Módulo FastAPI do serviço: settings | 277 | `4edb2bf45904` |
| [`apps/backend/accounts-api/pyproject.toml`](../apps/backend/accounts-api/pyproject.toml) | Configuração de lint, tipos e pytest | 260 | `4933a04b8ffa` |
| [`apps/backend/accounts-api/requirements-dev.txt`](../apps/backend/accounts-api/requirements-dev.txt) | Dependências Python de runtime/desenvolvimento/testes | 239 | `4763330d502d` |
| [`apps/backend/accounts-api/requirements.txt`](../apps/backend/accounts-api/requirements.txt) | Dependências Python de runtime/desenvolvimento/testes | 931 | `7b8f864bdbbf` |
| [`apps/backend/accounts-api/tests/__init__.py`](../apps/backend/accounts-api/tests/__init__.py) | Teste automatizado / fixture / vetor de regressão | 0 | `e69de29bb2d1` |
| [`apps/backend/accounts-api/tests/integration/__init__.py`](../apps/backend/accounts-api/tests/integration/__init__.py) | Teste automatizado / fixture / vetor de regressão | 0 | `e69de29bb2d1` |
| [`apps/backend/accounts-api/tests/integration/conftest.py`](../apps/backend/accounts-api/tests/integration/conftest.py) | Teste automatizado / fixture / vetor de regressão | 2272 | `c049e54b6336` |
| [`apps/backend/accounts-api/tests/integration/test_accounts.py`](../apps/backend/accounts-api/tests/integration/test_accounts.py) | Teste automatizado / fixture / vetor de regressão | 10860 | `5c37ce46b1de` |
| [`apps/backend/accounts-api/tests/integration/test_hardening.py`](../apps/backend/accounts-api/tests/integration/test_hardening.py) | Teste automatizado / fixture / vetor de regressão | 15818 | `b6743bcaa4ef` |
| [`apps/backend/accounts-api/tests/unit/__init__.py`](../apps/backend/accounts-api/tests/unit/__init__.py) | Teste automatizado / fixture / vetor de regressão | 0 | `e69de29bb2d1` |
| [`apps/backend/accounts-api/tests/unit/fakes.py`](../apps/backend/accounts-api/tests/unit/fakes.py) | Teste automatizado / fixture / vetor de regressão | 13111 | `0dbb45f758e0` |
| [`apps/backend/accounts-api/tests/unit/golden/README.md`](../apps/backend/accounts-api/tests/unit/golden/README.md) | Teste automatizado / fixture / vetor de regressão | 493 | `39378f65fc1a` |
| [`apps/backend/accounts-api/tests/unit/golden/accounts_golden.json`](../apps/backend/accounts-api/tests/unit/golden/accounts_golden.json) | Teste automatizado / fixture / vetor de regressão | 5440 | `7b73b8171b48` |
| [`apps/backend/accounts-api/tests/unit/test_admin.py`](../apps/backend/accounts-api/tests/unit/test_admin.py) | Teste automatizado / fixture / vetor de regressão | 4881 | `4dbf6f0050c9` |
| [`apps/backend/accounts-api/tests/unit/test_banking_extras.py`](../apps/backend/accounts-api/tests/unit/test_banking_extras.py) | Teste automatizado / fixture / vetor de regressão | 1054 | `56a7372146be` |
| [`apps/backend/accounts-api/tests/unit/test_domain.py`](../apps/backend/accounts-api/tests/unit/test_domain.py) | Teste automatizado / fixture / vetor de regressão | 889 | `dd65cc0b78be` |
| [`apps/backend/accounts-api/tests/unit/test_golden.py`](../apps/backend/accounts-api/tests/unit/test_golden.py) | Teste automatizado / fixture / vetor de regressão | 2216 | `ef82a64720fd` |
| [`apps/backend/accounts-api/tests/unit/test_payloads_and_presenters.py`](../apps/backend/accounts-api/tests/unit/test_payloads_and_presenters.py) | Teste automatizado / fixture / vetor de regressão | 5557 | `5f5bf5e1e48f` |
| [`apps/backend/accounts-api/tests/unit/test_pix.py`](../apps/backend/accounts-api/tests/unit/test_pix.py) | Teste automatizado / fixture / vetor de regressão | 3955 | `87813bcf16d1` |
| [`apps/backend/accounts-api/tests/unit/test_services.py`](../apps/backend/accounts-api/tests/unit/test_services.py) | Teste automatizado / fixture / vetor de regressão | 18990 | `185a07273ee4` |
| [`apps/backend/accounts-api/tests/unit/test_settings.py`](../apps/backend/accounts-api/tests/unit/test_settings.py) | Teste automatizado / fixture / vetor de regressão | 1480 | `4b935c603eac` |
| [`apps/backend/accounts-api/tests/unit/test_sql_contract.py`](../apps/backend/accounts-api/tests/unit/test_sql_contract.py) | Teste automatizado / fixture / vetor de regressão | 3421 | `9eccf86766ae` |
| [`apps/backend/auth-service/Dockerfile`](../apps/backend/auth-service/Dockerfile) | Imagem Docker: base, build, usuário e inicialização | 968 | `5b72cb492964` |
| [`apps/backend/auth-service/auth_service/__init__.py`](../apps/backend/auth-service/auth_service/__init__.py) | Módulo FastAPI do serviço: __init__ | 94 | `b8084eeef7ce` |
| [`apps/backend/auth-service/auth_service/__main__.py`](../apps/backend/auth-service/auth_service/__main__.py) | Módulo FastAPI do serviço: __main__ | 245 | `fc448776020b` |
| [`apps/backend/auth-service/auth_service/domain.py`](../apps/backend/auth-service/auth_service/domain.py) | Módulo FastAPI do serviço: domain | 1259 | `aaf6e4c2d874` |
| [`apps/backend/auth-service/auth_service/errors.py`](../apps/backend/auth-service/auth_service/errors.py) | Módulo FastAPI do serviço: errors | 470 | `2db383e813f2` |
| [`apps/backend/auth-service/auth_service/google_client.py`](../apps/backend/auth-service/auth_service/google_client.py) | Módulo FastAPI do serviço: google_client | 1973 | `c564dc328145` |
| [`apps/backend/auth-service/auth_service/google_oauth.py`](../apps/backend/auth-service/auth_service/google_oauth.py) | Módulo FastAPI do serviço: google_oauth | 2459 | `0138c98cb9d4` |
| [`apps/backend/auth-service/auth_service/main.py`](../apps/backend/auth-service/auth_service/main.py) | Módulo FastAPI do serviço: main | 3595 | `42c70a28bd9c` |
| [`apps/backend/auth-service/auth_service/metrics.py`](../apps/backend/auth-service/auth_service/metrics.py) | Módulo FastAPI do serviço: metrics | 883 | `238ea70e7b2b` |
| [`apps/backend/auth-service/auth_service/models.py`](../apps/backend/auth-service/auth_service/models.py) | Módulo FastAPI do serviço: models | 1347 | `a96a9dc2a71a` |
| [`apps/backend/auth-service/auth_service/passwords.py`](../apps/backend/auth-service/auth_service/passwords.py) | Módulo FastAPI do serviço: passwords | 2356 | `bd1b1350670f` |
| [`apps/backend/auth-service/auth_service/payloads.py`](../apps/backend/auth-service/auth_service/payloads.py) | Módulo FastAPI do serviço: payloads | 1508 | `f8fbbf8bac3d` |
| [`apps/backend/auth-service/auth_service/ports.py`](../apps/backend/auth-service/auth_service/ports.py) | Módulo FastAPI do serviço: ports | 3070 | `3cca33dc20c2` |
| [`apps/backend/auth-service/auth_service/repositories.py`](../apps/backend/auth-service/auth_service/repositories.py) | Módulo FastAPI do serviço: repositories | 7880 | `2ea5304d28fd` |
| [`apps/backend/auth-service/auth_service/routes.py`](../apps/backend/auth-service/auth_service/routes.py) | Módulo FastAPI do serviço: routes | 4176 | `962a1fe348be` |
| [`apps/backend/auth-service/auth_service/services.py`](../apps/backend/auth-service/auth_service/services.py) | Módulo FastAPI do serviço: services | 16651 | `8d723247fac9` |
| [`apps/backend/auth-service/auth_service/settings.py`](../apps/backend/auth-service/auth_service/settings.py) | Módulo FastAPI do serviço: settings | 1206 | `d656181e8235` |
| [`apps/backend/auth-service/pyproject.toml`](../apps/backend/auth-service/pyproject.toml) | Configuração de lint, tipos e pytest | 255 | `dac4129b720a` |
| [`apps/backend/auth-service/requirements-dev.txt`](../apps/backend/auth-service/requirements-dev.txt) | Dependências Python de runtime/desenvolvimento/testes | 239 | `4763330d502d` |
| [`apps/backend/auth-service/requirements.txt`](../apps/backend/auth-service/requirements.txt) | Dependências Python de runtime/desenvolvimento/testes | 986 | `754f565f62b0` |
| [`apps/backend/auth-service/tests/__init__.py`](../apps/backend/auth-service/tests/__init__.py) | Teste automatizado / fixture / vetor de regressão | 0 | `e69de29bb2d1` |
| [`apps/backend/auth-service/tests/integration/__init__.py`](../apps/backend/auth-service/tests/integration/__init__.py) | Teste automatizado / fixture / vetor de regressão | 0 | `e69de29bb2d1` |
| [`apps/backend/auth-service/tests/integration/conftest.py`](../apps/backend/auth-service/tests/integration/conftest.py) | Teste automatizado / fixture / vetor de regressão | 2012 | `f7dc664b7185` |
| [`apps/backend/auth-service/tests/integration/test_auth.py`](../apps/backend/auth-service/tests/integration/test_auth.py) | Teste automatizado / fixture / vetor de regressão | 6952 | `cfa8708c61af` |
| [`apps/backend/auth-service/tests/integration/test_contract.py`](../apps/backend/auth-service/tests/integration/test_contract.py) | Teste automatizado / fixture / vetor de regressão | 7508 | `c7871dd34a4b` |
| [`apps/backend/auth-service/tests/integration/test_google_oauth.py`](../apps/backend/auth-service/tests/integration/test_google_oauth.py) | Teste automatizado / fixture / vetor de regressão | 3760 | `fdebd5ba602f` |
| [`apps/backend/auth-service/tests/unit/__init__.py`](../apps/backend/auth-service/tests/unit/__init__.py) | Teste automatizado / fixture / vetor de regressão | 0 | `e69de29bb2d1` |
| [`apps/backend/auth-service/tests/unit/fakes.py`](../apps/backend/auth-service/tests/unit/fakes.py) | Teste automatizado / fixture / vetor de regressão | 10033 | `e7bdfff1fd88` |
| [`apps/backend/auth-service/tests/unit/golden/auth_golden.json`](../apps/backend/auth-service/tests/unit/golden/auth_golden.json) | Teste automatizado / fixture / vetor de regressão | 119529 | `9192efa5a2c5` |
| [`apps/backend/auth-service/tests/unit/test_cpf.py`](../apps/backend/auth-service/tests/unit/test_cpf.py) | Teste automatizado / fixture / vetor de regressão | 2240 | `1b51f18559a7` |
| [`apps/backend/auth-service/tests/unit/test_google_oauth.py`](../apps/backend/auth-service/tests/unit/test_google_oauth.py) | Teste automatizado / fixture / vetor de regressão | 5057 | `df8b1021116d` |
| [`apps/backend/auth-service/tests/unit/test_passwords.py`](../apps/backend/auth-service/tests/unit/test_passwords.py) | Teste automatizado / fixture / vetor de regressão | 3592 | `0555c005b805` |
| [`apps/backend/auth-service/tests/unit/test_services.py`](../apps/backend/auth-service/tests/unit/test_services.py) | Teste automatizado / fixture / vetor de regressão | 22287 | `7a18dcbafdaa` |
| [`apps/backend/auth-service/tests/unit/test_settings.py`](../apps/backend/auth-service/tests/unit/test_settings.py) | Teste automatizado / fixture / vetor de regressão | 3656 | `7bdbe88cbb88` |
| [`apps/backend/common/aurora_common/__init__.py`](../apps/backend/common/aurora_common/__init__.py) | Módulo reutilizado: __init__ | 244 | `4f2881a6890a` |
| [`apps/backend/common/aurora_common/asgi.py`](../apps/backend/common/aurora_common/asgi.py) | Módulo reutilizado: asgi | 4672 | `0a1ab32cf4b9` |
| [`apps/backend/common/aurora_common/auth.py`](../apps/backend/common/aurora_common/auth.py) | Módulo reutilizado: auth | 2102 | `dc57f566620e` |
| [`apps/backend/common/aurora_common/db.py`](../apps/backend/common/aurora_common/db.py) | Módulo reutilizado: db | 3925 | `4725292869cc` |
| [`apps/backend/common/aurora_common/dbcheck.py`](../apps/backend/common/aurora_common/dbcheck.py) | Módulo reutilizado: dbcheck | 1744 | `8a6ffcaf1292` |
| [`apps/backend/common/aurora_common/durations.py`](../apps/backend/common/aurora_common/durations.py) | Módulo reutilizado: durations | 1654 | `c5dc5fd0ab08` |
| [`apps/backend/common/aurora_common/errors.py`](../apps/backend/common/aurora_common/errors.py) | Módulo reutilizado: errors | 1744 | `105ca04375ac` |
| [`apps/backend/common/aurora_common/jsonlog.py`](../apps/backend/common/aurora_common/jsonlog.py) | Módulo reutilizado: jsonlog | 3255 | `2116ef945232` |
| [`apps/backend/common/aurora_common/metrics.py`](../apps/backend/common/aurora_common/metrics.py) | Módulo reutilizado: metrics | 2355 | `21fd7b6891b9` |
| [`apps/backend/common/aurora_common/netutil.py`](../apps/backend/common/aurora_common/netutil.py) | Módulo reutilizado: netutil | 1675 | `17937b2edd07` |
| [`apps/backend/common/aurora_common/runtime.py`](../apps/backend/common/aurora_common/runtime.py) | Módulo reutilizado: runtime | 1104 | `0ce1b18700c1` |
| [`apps/backend/common/aurora_common/security.py`](../apps/backend/common/aurora_common/security.py) | Módulo reutilizado: security | 5720 | `99125ab2e775` |
| [`apps/backend/common/aurora_common/settings.py`](../apps/backend/common/aurora_common/settings.py) | Módulo reutilizado: settings | 1992 | `0033bd3097db` |
| [`apps/backend/common/aurora_common/timefmt.py`](../apps/backend/common/aurora_common/timefmt.py) | Módulo reutilizado: timefmt | 587 | `b9d910f9e551` |
| [`apps/backend/common/aurora_common/validation.py`](../apps/backend/common/aurora_common/validation.py) | Módulo reutilizado: validation | 960 | `b0e9e56a5d29` |
| [`apps/backend/common/aurora_common/web.py`](../apps/backend/common/aurora_common/web.py) | Módulo reutilizado: web | 3900 | `ac71616dcbcb` |
| [`apps/backend/common/aurora_testing/__init__.py`](../apps/backend/common/aurora_testing/__init__.py) | Módulo FastAPI do serviço: __init__ | 394 | `999d01f95fe7` |
| [`apps/backend/common/aurora_testing/data.py`](../apps/backend/common/aurora_testing/data.py) | Módulo FastAPI do serviço: data | 1005 | `d4f2555814ca` |
| [`apps/backend/common/aurora_testing/metrics.py`](../apps/backend/common/aurora_testing/metrics.py) | Módulo FastAPI do serviço: metrics | 697 | `7a729a66d111` |
| [`apps/backend/common/aurora_testing/tokens.py`](../apps/backend/common/aurora_testing/tokens.py) | Módulo FastAPI do serviço: tokens | 1348 | `4203bc59b6de` |
| [`apps/backend/common/tests/__init__.py`](../apps/backend/common/tests/__init__.py) | Teste automatizado / fixture / vetor de regressão | 0 | `e69de29bb2d1` |
| [`apps/backend/common/tests/test_asgi.py`](../apps/backend/common/tests/test_asgi.py) | Teste automatizado / fixture / vetor de regressão | 6174 | `9c9df307ad1a` |
| [`apps/backend/common/tests/test_dbcheck.py`](../apps/backend/common/tests/test_dbcheck.py) | Teste automatizado / fixture / vetor de regressão | 2638 | `21a5b9067b94` |
| [`apps/backend/common/tests/test_jsonlog.py`](../apps/backend/common/tests/test_jsonlog.py) | Teste automatizado / fixture / vetor de regressão | 3434 | `691a901805e0` |
| [`apps/backend/common/tests/test_packaging.py`](../apps/backend/common/tests/test_packaging.py) | Teste automatizado / fixture / vetor de regressão | 7890 | `430089b43346` |
| [`apps/backend/common/tests/test_security.py`](../apps/backend/common/tests/test_security.py) | Teste automatizado / fixture / vetor de regressão | 6711 | `54976ea91099` |
| [`apps/backend/common/tests/test_settings_loader.py`](../apps/backend/common/tests/test_settings_loader.py) | Teste automatizado / fixture / vetor de regressão | 2350 | `e62870699183` |
| [`apps/backend/common/tests/test_testing_helpers.py`](../apps/backend/common/tests/test_testing_helpers.py) | Teste automatizado / fixture / vetor de regressão | 2960 | `20f764ed3a38` |
| [`apps/backend/common/tests/test_utils.py`](../apps/backend/common/tests/test_utils.py) | Teste automatizado / fixture / vetor de regressão | 6622 | `268f179f43a1` |
| [`apps/backend/payments-service/Dockerfile`](../apps/backend/payments-service/Dockerfile) | Imagem Docker: base, build, usuário e inicialização | 996 | `7c3e5f3e055c` |
| [`apps/backend/payments-service/payments_service/__init__.py`](../apps/backend/payments-service/payments_service/__init__.py) | Módulo FastAPI do serviço: __init__ | 139 | `3b83a83118b5` |
| [`apps/backend/payments-service/payments_service/__main__.py`](../apps/backend/payments-service/payments_service/__main__.py) | Módulo FastAPI do serviço: __main__ | 265 | `653dfb8b67d0` |
| [`apps/backend/payments-service/payments_service/accounts_client.py`](../apps/backend/payments-service/payments_service/accounts_client.py) | Módulo FastAPI do serviço: accounts_client | 1164 | `0f3c54df2d28` |
| [`apps/backend/payments-service/payments_service/main.py`](../apps/backend/payments-service/payments_service/main.py) | Módulo FastAPI do serviço: main | 1881 | `700a58b77675` |
| [`apps/backend/payments-service/payments_service/metrics.py`](../apps/backend/payments-service/payments_service/metrics.py) | Módulo FastAPI do serviço: metrics | 526 | `89bda8a38283` |
| [`apps/backend/payments-service/payments_service/payloads.py`](../apps/backend/payments-service/payments_service/payloads.py) | Módulo FastAPI do serviço: payloads | 1035 | `86ad28f16a13` |
| [`apps/backend/payments-service/payments_service/ports.py`](../apps/backend/payments-service/payments_service/ports.py) | Módulo FastAPI do serviço: ports | 999 | `1e2217e48287` |
| [`apps/backend/payments-service/payments_service/routes.py`](../apps/backend/payments-service/payments_service/routes.py) | Módulo FastAPI do serviço: routes | 1116 | `2d79f0957f1e` |
| [`apps/backend/payments-service/payments_service/services.py`](../apps/backend/payments-service/payments_service/services.py) | Módulo FastAPI do serviço: services | 3360 | `02d8aa576534` |
| [`apps/backend/payments-service/payments_service/settings.py`](../apps/backend/payments-service/payments_service/settings.py) | Módulo FastAPI do serviço: settings | 528 | `617ddd3e09d7` |
| [`apps/backend/payments-service/pyproject.toml`](../apps/backend/payments-service/pyproject.toml) | Configuração de lint, tipos e pytest | 248 | `2ed7d75ea1c3` |
| [`apps/backend/payments-service/requirements-dev.txt`](../apps/backend/payments-service/requirements-dev.txt) | Dependências Python de runtime/desenvolvimento/testes | 239 | `4763330d502d` |
| [`apps/backend/payments-service/requirements.txt`](../apps/backend/payments-service/requirements.txt) | Dependências Python de runtime/desenvolvimento/testes | 720 | `8c39f24a0ebe` |
| [`apps/backend/payments-service/tests/__init__.py`](../apps/backend/payments-service/tests/__init__.py) | Teste automatizado / fixture / vetor de regressão | 0 | `e69de29bb2d1` |
| [`apps/backend/payments-service/tests/integration/__init__.py`](../apps/backend/payments-service/tests/integration/__init__.py) | Teste automatizado / fixture / vetor de regressão | 0 | `e69de29bb2d1` |
| [`apps/backend/payments-service/tests/integration/test_payments_http.py`](../apps/backend/payments-service/tests/integration/test_payments_http.py) | Teste automatizado / fixture / vetor de regressão | 8279 | `bf59b8ac1795` |
| [`apps/backend/payments-service/tests/unit/__init__.py`](../apps/backend/payments-service/tests/unit/__init__.py) | Teste automatizado / fixture / vetor de regressão | 0 | `e69de29bb2d1` |
| [`apps/backend/payments-service/tests/unit/test_payments.py`](../apps/backend/payments-service/tests/unit/test_payments.py) | Teste automatizado / fixture / vetor de regressão | 10057 | `c11ff84435f9` |
| [`apps/backend/payments-service/tests/unit/test_settings.py`](../apps/backend/payments-service/tests/unit/test_settings.py) | Teste automatizado / fixture / vetor de regressão | 1592 | `725627a9b897` |
| [`apps/backend/pyproject.toml`](../apps/backend/pyproject.toml) | Configuração de lint, tipos e pytest | 1093 | `9e1ec554d021` |
| [`apps/backend/requirements-test.txt`](../apps/backend/requirements-test.txt) | Dependências Python de runtime/desenvolvimento/testes | 131 | `25dce4b7e6b7` |
| [`apps/backend/run-tests.sh`](../apps/backend/run-tests.sh) | Recurso do projeto (consulte o arquivo fonte) | 1798 | `772c49059970` |

## 03 · Frontend web

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`apps/frontend/Dockerfile`](../apps/frontend/Dockerfile) | Imagem Docker: base, build, usuário e inicialização | 240 | `04e6cbf36675` |
| [`apps/frontend/README.md`](../apps/frontend/README.md) | Documentação do componente | 8132 | `e97d2ada7f1b` |
| [`apps/frontend/package-lock.json`](../apps/frontend/package-lock.json) | Lock npm: resolução exata e transitiva; ver catálogo de versões | 30792 | `eeb1dab2eb36` |
| [`apps/frontend/package.json`](../apps/frontend/package.json) | Manifesto npm: dependências, scripts e ranges | 312 | `6aee57cc85c6` |
| [`apps/frontend/public/admin.html`](../apps/frontend/public/admin.html) | Tela HTML do frontend estático | 8038 | `924954013d6a` |
| [`apps/frontend/public/app.html`](../apps/frontend/public/app.html) | Tela HTML do frontend estático | 19908 | `a1f35e472e65` |
| [`apps/frontend/public/app.js`](../apps/frontend/public/app.js) | Comportamento JS da tela web (API, UI ou movimento) | 1679 | `b3e4ddeb8d74` |
| [`apps/frontend/public/assets/css/admin.css`](../apps/frontend/public/assets/css/admin.css) | Folha de estilo da tela web | 8573 | `9e55c0a20c78` |
| [`apps/frontend/public/assets/css/cadastro.css`](../apps/frontend/public/assets/css/cadastro.css) | Folha de estilo da tela web | 19370 | `77d0e6d71780` |
| [`apps/frontend/public/assets/css/conta.css`](../apps/frontend/public/assets/css/conta.css) | Folha de estilo da tela web | 31221 | `65cffc01c7ce` |
| [`apps/frontend/public/assets/css/dashboard.css`](../apps/frontend/public/assets/css/dashboard.css) | Folha de estilo da tela web | 32364 | `d0006d2c12b3` |
| [`apps/frontend/public/assets/css/login.css`](../apps/frontend/public/assets/css/login.css) | Folha de estilo da tela web | 21432 | `8c5899d1b400` |
| [`apps/frontend/public/assets/css/motion.css`](../apps/frontend/public/assets/css/motion.css) | Folha de estilo da tela web | 8817 | `f6f54be532e1` |
| [`apps/frontend/public/assets/css/pagamentos.css`](../apps/frontend/public/assets/css/pagamentos.css) | Folha de estilo da tela web | 40680 | `71c9b3599645` |
| [`apps/frontend/public/assets/css/perfil.css`](../apps/frontend/public/assets/css/perfil.css) | Folha de estilo da tela web | 23924 | `62eeadb8782a` |
| [`apps/frontend/public/assets/css/pix.css`](../apps/frontend/public/assets/css/pix.css) | Folha de estilo da tela web | 27937 | `343b7d269e8e` |
| [`apps/frontend/public/assets/css/transferencias.css`](../apps/frontend/public/assets/css/transferencias.css) | Folha de estilo da tela web | 29096 | `9e3e1a9659fa` |
| [`apps/frontend/public/assets/images/logo.png`](../apps/frontend/public/assets/images/logo.png) | Recurso do projeto (consulte o arquivo fonte) | 862538 | `b03a7a5355c4` |
| [`apps/frontend/public/assets/js/admin.js`](../apps/frontend/public/assets/js/admin.js) | Comportamento JS da tela web (API, UI ou movimento) | 10571 | `b90cb326f852` |
| [`apps/frontend/public/assets/js/cadastro.js`](../apps/frontend/public/assets/js/cadastro.js) | Comportamento JS da tela web (API, UI ou movimento) | 6812 | `1321d719b7bf` |
| [`apps/frontend/public/assets/js/conta.js`](../apps/frontend/public/assets/js/conta.js) | Comportamento JS da tela web (API, UI ou movimento) | 15112 | `06a137808dd6` |
| [`apps/frontend/public/assets/js/dashboard.js`](../apps/frontend/public/assets/js/dashboard.js) | Comportamento JS da tela web (API, UI ou movimento) | 23346 | `eea87576aad8` |
| [`apps/frontend/public/assets/js/login.js`](../apps/frontend/public/assets/js/login.js) | Comportamento JS da tela web (API, UI ou movimento) | 6396 | `c34bd87003ef` |
| [`apps/frontend/public/assets/js/motion.js`](../apps/frontend/public/assets/js/motion.js) | Comportamento JS da tela web (API, UI ou movimento) | 4093 | `651c4d2202eb` |
| [`apps/frontend/public/assets/js/pagamentos.js`](../apps/frontend/public/assets/js/pagamentos.js) | Comportamento JS da tela web (API, UI ou movimento) | 10246 | `83e10abd8db3` |
| [`apps/frontend/public/assets/js/perfil.js`](../apps/frontend/public/assets/js/perfil.js) | Comportamento JS da tela web (API, UI ou movimento) | 30616 | `34692497c31d` |
| [`apps/frontend/public/assets/js/pix.js`](../apps/frontend/public/assets/js/pix.js) | Comportamento JS da tela web (API, UI ou movimento) | 15114 | `9a148fdc4f23` |
| [`apps/frontend/public/assets/js/transferencias.js`](../apps/frontend/public/assets/js/transferencias.js) | Comportamento JS da tela web (API, UI ou movimento) | 11614 | `d9c0e47e6950` |
| [`apps/frontend/public/cadastro.html`](../apps/frontend/public/cadastro.html) | Tela HTML do frontend estático | 12679 | `b71807da9732` |
| [`apps/frontend/public/conta.html`](../apps/frontend/public/conta.html) | Tela HTML do frontend estático | 21906 | `b3bb704f7651` |
| [`apps/frontend/public/dashboard.html`](../apps/frontend/public/dashboard.html) | Tela HTML do frontend estático | 10229 | `fa59148b03a7` |
| [`apps/frontend/public/index.html`](../apps/frontend/public/index.html) | Tela HTML do frontend estático | 49715 | `823b57337215` |
| [`apps/frontend/public/login.html`](../apps/frontend/public/login.html) | Tela HTML do frontend estático | 10844 | `2d561f5beb38` |
| [`apps/frontend/public/pagamentos.html`](../apps/frontend/public/pagamentos.html) | Tela HTML do frontend estático | 22039 | `cf6484615f3a` |
| [`apps/frontend/public/perfil.html`](../apps/frontend/public/perfil.html) | Tela HTML do frontend estático | 15980 | `f7c0fea44242` |
| [`apps/frontend/public/pix.html`](../apps/frontend/public/pix.html) | Tela HTML do frontend estático | 26581 | `17e5487c25d5` |
| [`apps/frontend/public/styles.css`](../apps/frontend/public/styles.css) | Folha de estilo da tela web | 4808 | `a747f7ce9c8c` |
| [`apps/frontend/public/transferencias.html`](../apps/frontend/public/transferencias.html) | Tela HTML do frontend estático | 23411 | `763f61a6eb37` |
| [`apps/frontend/server.js`](../apps/frontend/server.js) | Código de execução JavaScript | 1863 | `41f45cb82138` |

## 04 · Portal histórico/inativo

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`apps/portal/Dockerfile`](../apps/portal/Dockerfile) | Imagem Docker: base, build, usuário e inicialização | 240 | `04e6cbf36675` |
| [`apps/portal/package-lock.json`](../apps/portal/package-lock.json) | Lock npm: resolução exata e transitiva; ver catálogo de versões | 30788 | `cdca192e387d` |
| [`apps/portal/package.json`](../apps/portal/package.json) | Manifesto npm: dependências, scripts e ranges | 310 | `89e1a4c62c03` |
| [`apps/portal/public/app.html`](../apps/portal/public/app.html) | Aplicação portal legada, não publicada no Compose principal | 19782 | `43b384548246` |
| [`apps/portal/public/app.js`](../apps/portal/public/app.js) | Aplicação portal legada, não publicada no Compose principal | 19138 | `0ddebf825d89` |
| [`apps/portal/public/index.html`](../apps/portal/public/index.html) | Aplicação portal legada, não publicada no Compose principal | 10060 | `e0ed74ce0ed4` |
| [`apps/portal/public/styles.css`](../apps/portal/public/styles.css) | Aplicação portal legada, não publicada no Compose principal | 4808 | `a747f7ce9c8c` |
| [`apps/portal/server.js`](../apps/portal/server.js) | Aplicação portal legada, não publicada no Compose principal | 1861 | `d2719364a0c4` |

## 05 · Aplicativo Expo/React Native

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`apps/mobile/.dockerignore`](../apps/mobile/.dockerignore) | Recurso do projeto (consulte o arquivo fonte) | 61 | `107eb5e2bdc8` |
| [`apps/mobile/App.js`](../apps/mobile/App.js) | Tela principal mobile React Native | 46293 | `8aab56857a75` |
| [`apps/mobile/Dockerfile`](../apps/mobile/Dockerfile) | Imagem Docker: base, build, usuário e inicialização | 236 | `05df8cc4b2f3` |
| [`apps/mobile/README.md`](../apps/mobile/README.md) | Documentação do componente | 3636 | `4310a4f9ed1d` |
| [`apps/mobile/api-endpoint.js`](../apps/mobile/api-endpoint.js) | Integração HTTPS, NFC ou sessão para mobile | 748 | `44f601f31438` |
| [`apps/mobile/app.json`](../apps/mobile/app.json) | Dados/configuração JSON | 903 | `cfbe4903ea7a` |
| [`apps/mobile/assets/cj-bank-banner.base64.json`](../apps/mobile/assets/cj-bank-banner.base64.json) | Dados/configuração JSON | 5616 | `ffe6b0061986` |
| [`apps/mobile/banking-logic.js`](../apps/mobile/banking-logic.js) | Código de execução JavaScript | 3839 | `9d159878e65c` |
| [`apps/mobile/components.js`](../apps/mobile/components.js) | Código de execução JavaScript | 4568 | `908749eff29a` |
| [`apps/mobile/design-system.js`](../apps/mobile/design-system.js) | Código de execução JavaScript | 1073 | `ed43029c8e87` |
| [`apps/mobile/eas.json`](../apps/mobile/eas.json) | Dados/configuração JSON | 411 | `ef9559088dfd` |
| [`apps/mobile/formatting.js`](../apps/mobile/formatting.js) | Código de execução JavaScript | 170 | `7fe52de6eda6` |
| [`apps/mobile/nfc-api.js`](../apps/mobile/nfc-api.js) | Integração HTTPS, NFC ou sessão para mobile | 116 | `007a83f88dbb` |
| [`apps/mobile/nfc-api.web.js`](../apps/mobile/nfc-api.web.js) | Integração HTTPS, NFC ou sessão para mobile | 664 | `4fa08d4fc483` |
| [`apps/mobile/package-lock.json`](../apps/mobile/package-lock.json) | Lock npm: resolução exata e transitiva; ver catálogo de versões | 231582 | `e9c325d14bd9` |
| [`apps/mobile/package.json`](../apps/mobile/package.json) | Manifesto npm: dependências, scripts e ranges | 1126 | `07464292427c` |
| [`apps/mobile/plugins/withCjNetworkSecurity.js`](../apps/mobile/plugins/withCjNetworkSecurity.js) | Código de execução JavaScript | 2107 | `0f674430e829` |
| [`apps/mobile/session-store.js`](../apps/mobile/session-store.js) | Integração HTTPS, NFC ou sessão para mobile | 162 | `77257738e83f` |
| [`apps/mobile/session-store.web.js`](../apps/mobile/session-store.web.js) | Integração HTTPS, NFC ou sessão para mobile | 1054 | `c2f49fda7675` |
| [`apps/mobile/start-expo.sh`](../apps/mobile/start-expo.sh) | Recurso do projeto (consulte o arquivo fonte) | 106 | `0aee40b6027c` |
| [`apps/mobile/styles.js`](../apps/mobile/styles.js) | Código de execução JavaScript | 20039 | `9544b01928f1` |
| [`apps/mobile/test/banking-logic.test.cjs`](../apps/mobile/test/banking-logic.test.cjs) | Teste automatizado / fixture / vetor de regressão | 5662 | `ecebc5b59766` |
| [`apps/mobile/test/mobile-https-contract.test.cjs`](../apps/mobile/test/mobile-https-contract.test.cjs) | Teste automatizado / fixture / vetor de regressão | 3660 | `049e401b2f97` |
| [`apps/mobile/vendor/deepmerge/LICENSE.txt`](../apps/mobile/vendor/deepmerge/LICENSE.txt) | Dependência deepmerge local e respectiva documentação/testes | 1116 | `500307871834` |
| [`apps/mobile/vendor/deepmerge/README.md`](../apps/mobile/vendor/deepmerge/README.md) | Dependência deepmerge local e respectiva documentação/testes | 731 | `c052ed1946f1` |
| [`apps/mobile/vendor/deepmerge/index.d.ts`](../apps/mobile/vendor/deepmerge/index.d.ts) | Dependência deepmerge local e respectiva documentação/testes | 837 | `8ce7636acc40` |
| [`apps/mobile/vendor/deepmerge/index.js`](../apps/mobile/vendor/deepmerge/index.js) | Dependência deepmerge local e respectiva documentação/testes | 3104 | `c7afaf02c6d7` |
| [`apps/mobile/vendor/deepmerge/package.json`](../apps/mobile/vendor/deepmerge/package.json) | Manifesto npm: dependências, scripts e ranges | 460 | `015eb46af21b` |
| [`apps/mobile/vendor/deepmerge/test/security.test.cjs`](../apps/mobile/vendor/deepmerge/test/security.test.cjs) | Teste automatizado / fixture / vetor de regressão | 1567 | `70d697581a8f` |
| [`apps/mobile/web-fonts.js`](../apps/mobile/web-fonts.js) | Código de execução JavaScript | 579 | `a98a49b77005` |

## 06 · Rede HTTP e proxy TLS

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`apps/firewall/README.md`](../apps/firewall/README.md) | Documentação do componente | 5106 | `b546ad620ea6` |
| [`apps/firewall/nginx.conf`](../apps/firewall/nginx.conf) | Proxy Nginx: listener, roteamento, segurança e headers | 4892 | `bd78a64b8c76` |
| [`apps/gateway/nginx.conf`](../apps/gateway/nginx.conf) | Proxy Nginx: listener, roteamento, segurança e headers | 5356 | `b94072f06a54` |
| [`apps/tls-edge/nginx.conf`](../apps/tls-edge/nginx.conf) | Proxy Nginx: listener, roteamento, segurança e headers | 1681 | `e9abd6d2bccf` |

## 07 · Auto scaling e carga sintética

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`apps/autoscaler/Dockerfile`](../apps/autoscaler/Dockerfile) | Imagem Docker: base, build, usuário e inicialização | 525 | `89c0bf8eca32` |
| [`apps/autoscaler/README.md`](../apps/autoscaler/README.md) | Documentação do componente | 2328 | `ec7ab8f8077e` |
| [`apps/autoscaler/index.js`](../apps/autoscaler/index.js) | Código de execução JavaScript | 5896 | `5169de3c288e` |
| [`apps/autoscaler/package-lock.json`](../apps/autoscaler/package-lock.json) | Lock npm: resolução exata e transitiva; ver catálogo de versões | 183 | `b0036d3338fe` |
| [`apps/autoscaler/package.json`](../apps/autoscaler/package.json) | Manifesto npm: dependências, scripts e ranges | 248 | `85e1da81e1e3` |
| [`apps/load-generator/Dockerfile`](../apps/load-generator/Dockerfile) | Imagem Docker: base, build, usuário e inicialização | 205 | `29fad450df92` |
| [`apps/load-generator/index.js`](../apps/load-generator/index.js) | Código de execução JavaScript | 3977 | `1b9ba126aee0` |
| [`apps/load-generator/package-lock.json`](../apps/load-generator/package-lock.json) | Lock npm: resolução exata e transitiva; ver catálogo de versões | 191 | `8b2c24c2894f` |
| [`apps/load-generator/package.json`](../apps/load-generator/package.json) | Manifesto npm: dependências, scripts e ranges | 304 | `d0b6fb6e1c75` |

## 08 · Compose e banco de dados

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`db/healthcheck.sh`](../db/healthcheck.sh) | Recurso do projeto (consulte o arquivo fonte) | 359 | `6ddc8bdc2a09` |
| [`db/mariadb/001_schema.sql`](../db/mariadb/001_schema.sql) | Esquema/roles SQL do MariaDB (executado na inicialização de volume novo) | 11655 | `650a2f14d6f0` |
| [`db/mariadb/002_app_role.sh`](../db/mariadb/002_app_role.sh) | Criação de usuário/permite privilégios no primeiro init MariaDB | 1059 | `a878cc2ee04b` |
| [`db/mariadb/003_zabbix_monitor.sh`](../db/mariadb/003_zabbix_monitor.sh) | Criação de usuário/permite privilégios no primeiro init MariaDB | 977 | `3f672a20e8c6` |
| [`db/mariadb/004_staff_admin.sql`](../db/mariadb/004_staff_admin.sql) | Esquema/roles SQL do MariaDB (executado na inicialização de volume novo) | 2628 | `f42a0a1c9ebc` |
| [`infra/.env.example`](../infra/.env.example) | Modelo público das variáveis de ambiente (sem segredos reais) | 4241 | `d1ce14ad90b4` |
| [`infra/docker-compose.https.yml`](../infra/docker-compose.https.yml) | Overlay/base Docker Compose: serviços, redes, recursos e volumes | 1454 | `ef8aa2a1b627` |
| [`infra/docker-compose.security.yml`](../infra/docker-compose.security.yml) | Overlay/base Docker Compose: serviços, redes, recursos e volumes | 5152 | `a22e03b5c401` |
| [`infra/docker-compose.test.yml`](../infra/docker-compose.test.yml) | Overlay/base Docker Compose: serviços, redes, recursos e volumes | 1394 | `8aa2dad0c88b` |
| [`infra/docker-compose.yml`](../infra/docker-compose.yml) | Overlay/base Docker Compose: serviços, redes, recursos e volumes | 18276 | `d773635a198f` |

## 09 · Logs e retenção

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`logging/alloy/config.alloy`](../logging/alloy/config.alloy) | Configuração da coleta/retenção de logs | 1356 | `9fb6561fb009` |
| [`logging/loki/loki-config.yml`](../logging/loki/loki-config.yml) | Configuração da coleta/retenção de logs | 864 | `8a1bc5d4bdf6` |

## 10 · MITRE ATT&CK e correlação

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`monitoring/mitre/alert-technique-mapping.yml`](../monitoring/mitre/alert-technique-mapping.yml) | Catálogo/regras/correlação MITRE (opcional ou declarativo) | 6623 | `4f75767a001b` |
| [`monitoring/mitre/compose.mitre.yml`](../monitoring/mitre/compose.mitre.yml) | Catálogo/regras/correlação MITRE (opcional ou declarativo) | 780 | `5f05817b6b69` |
| [`monitoring/mitre/compose.mitre.yml.bak`](../monitoring/mitre/compose.mitre.yml.bak) | Catálogo/regras/correlação MITRE (opcional ou declarativo) | 637 | `39890b4d5da2` |
| [`monitoring/mitre/data/enterprise-attack-19.2.json`](../monitoring/mitre/data/enterprise-attack-19.2.json) | Base STIX MITRE ATT&CK Enterprise 19.2 (dataset; não é serviço) | 53835637 | `8b8a9c8cc9e5` |
| [`monitoring/mitre/data/version.txt`](../monitoring/mitre/data/version.txt) | Catálogo/regras/correlação MITRE (opcional ou declarativo) | 190 | `7dbce2b8defd` |
| [`monitoring/mitre/inventory.yml`](../monitoring/mitre/inventory.yml) | Catálogo/regras/correlação MITRE (opcional ou declarativo) | 6352 | `4b91be010736` |
| [`monitoring/mitre/output/events.jsonl`](../monitoring/mitre/output/events.jsonl) | Resultado gerado/capturado da correlação MITRE (evidência, não runtime garantido) | 11147 | `a4feba0cce2e` |
| [`monitoring/mitre/output/techniques-platform-filtered.json`](../monitoring/mitre/output/techniques-platform-filtered.json) | Resultado gerado/capturado da correlação MITRE (evidência, não runtime garantido) | 1852096 | `c5eabb755686` |
| [`monitoring/mitre/output/techniques-with-detection-strategy.json`](../monitoring/mitre/output/techniques-with-detection-strategy.json) | Resultado gerado/capturado da correlação MITRE (evidência, não runtime garantido) | 1852096 | `c5eabb755686` |
| [`monitoring/mitre/output/techniques-without-detection-strategy.json`](../monitoring/mitre/output/techniques-without-detection-strategy.json) | Resultado gerado/capturado da correlação MITRE (evidência, não runtime garantido) | 2 | `0637a088a01e` |
| [`monitoring/mitre/receiver/Dockerfile`](../monitoring/mitre/receiver/Dockerfile) | Imagem Docker: base, build, usuário e inicialização | 207 | `941560cb9ab9` |
| [`monitoring/mitre/receiver/app.py`](../monitoring/mitre/receiver/app.py) | Catálogo/regras/correlação MITRE (opcional ou declarativo) | 4491 | `7747ef3cd416` |
| [`monitoring/mitre/receiver/requirements.txt`](../monitoring/mitre/receiver/requirements.txt) | Dependências Python de runtime/desenvolvimento/testes | 33 | `cbbf4c212ce2` |
| [`monitoring/mitre/scripts/process_attack.py`](../monitoring/mitre/scripts/process_attack.py) | Catálogo/regras/correlação MITRE (opcional ou declarativo) | 6427 | `c69db0afe8fa` |

## 11 · Zabbix

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`monitoring/zabbix/README.md`](../monitoring/zabbix/README.md) | Documentação do componente | 5669 | `36a10169cd5a` |
| [`monitoring/zabbix/bootstrap.py`](../monitoring/zabbix/bootstrap.py) | Provisionamento Zabbix: API, host, template e usuário Grafana | 11184 | `843c99a1c34c` |
| [`monitoring/zabbix/templates/template_db_mysql_agent2.yaml`](../monitoring/zabbix/templates/template_db_mysql_agent2.yaml) | Template de coleta Zabbix versionado | 70636 | `3c761de41fd9` |
| [`monitoring/zabbix/templates/template_db_postgresql_agent2.yaml`](../monitoring/zabbix/templates/template_db_postgresql_agent2.yaml) | Template de coleta Zabbix versionado | 102817 | `f1f3066e79d6` |

## 12 · Grafana e dashboards

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`monitoring/grafana/provisioning/dashboards/dashboards.yml`](../monitoring/grafana/provisioning/dashboards/dashboards.yml) | Configuração declarativa de coleta, alertas ou provisionamento | 238 | `6cff58c1c053` |
| [`monitoring/grafana/provisioning/dashboards/json/disponibilidade-servicos.json`](../monitoring/grafana/provisioning/dashboards/json/disponibilidade-servicos.json) | Dashboard Grafana versionado (consultas, painéis e datasource) | 35544 | `aa8e720d3233` |
| [`monitoring/grafana/provisioning/dashboards/json/overview.json`](../monitoring/grafana/provisioning/dashboards/json/overview.json) | Dashboard Grafana versionado (consultas, painéis e datasource) | 6804 | `a37bd0f9a455` |
| [`monitoring/grafana/provisioning/dashboards/json/transacoes-bancarias.json`](../monitoring/grafana/provisioning/dashboards/json/transacoes-bancarias.json) | Dashboard Grafana versionado (consultas, painéis e datasource) | 28922 | `8c83a8836589` |
| [`monitoring/grafana/provisioning/datasources/datasources.yml`](../monitoring/grafana/provisioning/datasources/datasources.yml) | Configuração declarativa de coleta, alertas ou provisionamento | 765 | `dc01ecf72116` |
| [`monitoring/grafana/provisioning/plugins/zabbix.yml`](../monitoring/grafana/provisioning/plugins/zabbix.yml) | Configuração declarativa de coleta, alertas ou provisionamento | 92 | `284f9c29abd8` |

## 13 · Prometheus / alertas e observabilidade

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`monitoring/README.md`](../monitoring/README.md) | Documentação do componente | 31651 | `37310924f4df` |
| [`monitoring/alertmanager/alertmanager.yml`](../monitoring/alertmanager/alertmanager.yml) | Configuração declarativa de coleta, alertas ou provisionamento | 821 | `19b030d94c2a` |
| [`monitoring/alertmanager/alertmanager.yml.bak`](../monitoring/alertmanager/alertmanager.yml.bak) | Backup versionado (não presumir ser arquivo ativo) | 938 | `255ea50bd021` |
| [`monitoring/prometheus/alert-rules.yml`](../monitoring/prometheus/alert-rules.yml) | Configuração declarativa de coleta, alertas ou provisionamento | 3460 | `6f2d5d395390` |
| [`monitoring/prometheus/prometheus.yml`](../monitoring/prometheus/prometheus.yml) | Configuração declarativa de coleta, alertas ou provisionamento | 1460 | `c784bbaf5a94` |

## 14 · Kubernetes de referência

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`k8s/00-namespace.yaml`](../k8s/00-namespace.yaml) | Manifesto Kubernetes de referência (não aplicado pelo Compose) | 62 | `f08812441de3` |
| [`k8s/01-secrets.example.yaml`](../k8s/01-secrets.example.yaml) | Manifesto Kubernetes de referência (não aplicado pelo Compose) | 739 | `1b01e5e01cbc` |
| [`k8s/02-configmap.yaml`](../k8s/02-configmap.yaml) | Manifesto Kubernetes de referência (não aplicado pelo Compose) | 308 | `ca36b1d39b98` |
| [`k8s/03-mariadb.yaml`](../k8s/03-mariadb.yaml) | Manifesto Kubernetes de referência (não aplicado pelo Compose) | 2206 | `74d9d35c5b52` |
| [`k8s/04-backend-services.yaml`](../k8s/04-backend-services.yaml) | Manifesto Kubernetes de referência (não aplicado pelo Compose) | 5931 | `292d8ee95f87` |
| [`k8s/05-frontend.yaml`](../k8s/05-frontend.yaml) | Manifesto Kubernetes de referência (não aplicado pelo Compose) | 1171 | `dc53c039b0d1` |
| [`k8s/06-ingress.yaml`](../k8s/06-ingress.yaml) | Manifesto Kubernetes de referência (não aplicado pelo Compose) | 1196 | `e1766c23bdee` |
| [`k8s/07-pix-ingress.yaml`](../k8s/07-pix-ingress.yaml) | Manifesto Kubernetes de referência (não aplicado pelo Compose) | 606 | `30d525ede5f6` |

## 15 · Scripts operacionais e de teste

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`scripts/admin-grant-role.sh`](../scripts/admin-grant-role.sh) | Operação/validação: admin-grant-role | 901 | `0908ae13557f` |
| [`scripts/admin-revoke-role.sh`](../scripts/admin-revoke-role.sh) | Operação/validação: admin-revoke-role | 819 | `78da70373d2c` |
| [`scripts/check-grafana-dashboards.py`](../scripts/check-grafana-dashboards.py) | Operação/validação: check-grafana-dashboards | 2044 | `736fc633a689` |
| [`scripts/dev-ca.sh`](../scripts/dev-ca.sh) | Operação/validação: dev-ca | 2713 | `c9801ce93e62` |
| [`scripts/golden/generate_golden_vectors.js`](../scripts/golden/generate_golden_vectors.js) | Operação/validação: generate_golden_vectors.js | 5785 | `0d0be005b2f2` |
| [`scripts/migrate-admin.sh`](../scripts/migrate-admin.sh) | Operação/validação: migrate-admin | 410 | `5ca004eb50be` |
| [`scripts/migrate-db.sh`](../scripts/migrate-db.sh) | Operação/validação: migrate-db | 1549 | `c3156a8a0a46` |
| [`scripts/smoke-test.sh`](../scripts/smoke-test.sh) | Operação/validação: smoke-test | 6285 | `0f9bfdd5bf96` |
| [`scripts/test-admin-console.cjs`](../scripts/test-admin-console.cjs) | Operação/validação: test-admin-console | 1539 | `b7c05a12a809` |
| [`scripts/test-cjbank-local.sh`](../scripts/test-cjbank-local.sh) | Operação/validação: test-cjbank-local | 2770 | `8961c3d47251` |
| [`scripts/test-firewall.sh`](../scripts/test-firewall.sh) | Operação/validação: test-firewall | 2712 | `43e2dcebfac7` |
| [`scripts/test-frontend-integration.cjs`](../scripts/test-frontend-integration.cjs) | Operação/validação: test-frontend-integration | 4521 | `5db29d596cf3` |
| [`scripts/test-frontend-motion.cjs`](../scripts/test-frontend-motion.cjs) | Operação/validação: test-frontend-motion | 1421 | `a3debe469e80` |
| [`scripts/test-https.sh`](../scripts/test-https.sh) | Operação/validação: test-https | 602 | `4b053139fc59` |
| [`scripts/test-network.sh`](../scripts/test-network.sh) | Operação/validação: test-network | 17195 | `d0a758bde61e` |
| [`scripts/trust-dev-ca.sh`](../scripts/trust-dev-ca.sh) | Operação/validação: trust-dev-ca | 4276 | `626d9923b4bb` |
| [`scripts/up-cjbank-local.sh`](../scripts/up-cjbank-local.sh) | Operação/validação: up-cjbank-local | 4305 | `88315883787b` |
| [`scripts/up-https.sh`](../scripts/up-https.sh) | Operação/validação: up-https | 3533 | `fc8723d5206f` |
| [`scripts/validate-cjbank-total.sh`](../scripts/validate-cjbank-total.sh) | Operação/validação: validate-cjbank-total | 19403 | `be92d4390917` |
| [`scripts/validate-e2e.sh`](../scripts/validate-e2e.sh) | Operação/validação: validate-e2e | 22062 | `ff11f366afb5` |
| [`scripts/validate-extreme.sh`](../scripts/validate-extreme.sh) | Operação/validação: validate-extreme | 34908 | `bf8127c70f64` |
| [`scripts/validate-grafana-provisioning.py`](../scripts/validate-grafana-provisioning.py) | Operação/validação: validate-grafana-provisioning | 5495 | `97e3dc656a7c` |

## 16 · Documentação e diagramas

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`docs/ALLOY_DOCKER_FILES.md`](../docs/ALLOY_DOCKER_FILES.md) | Documento técnico: ALLOY_DOCKER_FILES | 2141 | `046fabc6365a` |
| [`docs/ARCHITECTURE_CURRENT.md`](../docs/ARCHITECTURE_CURRENT.md) | Documento técnico: ARCHITECTURE_CURRENT | 9824 | `b92c8a1af7d2` |
| [`docs/DEPLOYMENT_MODES.md`](../docs/DEPLOYMENT_MODES.md) | Documento técnico: DEPLOYMENT_MODES | 4595 | `668ae5f6ba2d` |
| [`docs/FRONTEND_REDESIGN_REFERENCES.md`](../docs/FRONTEND_REDESIGN_REFERENCES.md) | Documento técnico: FRONTEND_REDESIGN_REFERENCES | 14092 | `e2900a79d1bf` |
| [`docs/HTTPS_LOCAL_CJBANK.md`](../docs/HTTPS_LOCAL_CJBANK.md) | Documento técnico: HTTPS_LOCAL_CJBANK | 18996 | `5a163bc90693` |
| [`docs/INSTALLATION_AND_TEST_HISTORY.md`](../docs/INSTALLATION_AND_TEST_HISTORY.md) | Documento técnico: INSTALLATION_AND_TEST_HISTORY | 15313 | `3e289986f3d2` |
| [`docs/INSTALL_HTTPS_NEW_PC.md`](../docs/INSTALL_HTTPS_NEW_PC.md) | Documento técnico: INSTALL_HTTPS_NEW_PC | 13239 | `bc9a96e24db8` |
| [`docs/MANAGER_CONSOLE.md`](../docs/MANAGER_CONSOLE.md) | Documento técnico: MANAGER_CONSOLE | 4501 | `2aebee8eee2d` |
| [`docs/MOBILE_HTTPS_CA.md`](../docs/MOBILE_HTTPS_CA.md) | Documento técnico: MOBILE_HTTPS_CA | 6530 | `3454c9f24b1d` |
| [`docs/OBSERVABILITY_CURRENT.md`](../docs/OBSERVABILITY_CURRENT.md) | Documento técnico: OBSERVABILITY_CURRENT | 6767 | `65fa000272e1` |
| [`docs/OPERATIONS_RUNBOOK.md`](../docs/OPERATIONS_RUNBOOK.md) | Documento técnico: OPERATIONS_RUNBOOK | 9293 | `4f9e2e97a0aa` |
| [`docs/PROJECT_DECISIONS_HISTORY.md`](../docs/PROJECT_DECISIONS_HISTORY.md) | Documento técnico: PROJECT_DECISIONS_HISTORY | 6397 | `f71a37da52f3` |
| [`docs/README.md`](../docs/README.md) | Documento técnico: README | 6874 | `139fbb8e45ed` |
| [`docs/SECURITY_BOUNDARIES.md`](../docs/SECURITY_BOUNDARIES.md) | Documento técnico: SECURITY_BOUNDARIES | 7032 | `e6cf5796474d` |
| [`docs/SERVICES_AND_CONTRACTS.md`](../docs/SERVICES_AND_CONTRACTS.md) | Documento técnico: SERVICES_AND_CONTRACTS | 7865 | `618dc72b26b2` |
| [`docs/VALIDATION_MATRIX.md`](../docs/VALIDATION_MATRIX.md) | Documento técnico: VALIDATION_MATRIX | 8497 | `61b067b2b951` |
| [`docs/architecture.md`](../docs/architecture.md) | Documento técnico: architecture | 16206 | `b2e06e0658af` |
| [`docs/backend-python-migration.md`](../docs/backend-python-migration.md) | Documento técnico: backend-python-migration | 19488 | `7b16f2dab696` |
| [`docs/diagrams/CJ-Bank-Arquitetura-Atual.drawio`](../docs/diagrams/CJ-Bank-Arquitetura-Atual.drawio) | Diagrama de arquitetura (editável/renderizado) | 260248 | `80eb44adeb57` |
| [`docs/diagrams/CJ-Bank-Arquitetura-Atual.svg`](../docs/diagrams/CJ-Bank-Arquitetura-Atual.svg) | Diagrama de arquitetura (editável/renderizado) | 30435 | `2b42b7dc61e9` |
| [`docs/diagrams/README.md`](../docs/diagrams/README.md) | Documento técnico: README | 3341 | `b3f1000dd813` |
| [`docs/incidente-simulado.md`](../docs/incidente-simulado.md) | Documento técnico: incidente-simulado | 9613 | `88ff11abeadf` |
| [`docs/kubernetes-migration.md`](../docs/kubernetes-migration.md) | Documento técnico: kubernetes-migration | 5294 | `c6be110160fa` |
| [`docs/pix-api.md`](../docs/pix-api.md) | Documento técnico: pix-api | 2130 | `0c1e6fd900c3` |
| [`docs/validation-2026-10-29.md`](../docs/validation-2026-10-29.md) | Documento técnico: validation-2026-10-29 | 6634 | `505a923cdf5a` |
| [`docs/API_FLUXOS_DADOS_MAIN.md`](../docs/API_FLUXOS_DADOS_MAIN.md) | Documento técnico auditado: API_FLUXOS_DADOS_MAIN.md | 21232 | `f9027ceeebc4` |
| [`docs/AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16.md`](../docs/AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16.md) | Documento técnico auditado: AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16.md | 9534 | `d41cd8a9db4a` |
| [`docs/CI_TESTES_OPERACAO_MAIN.md`](../docs/CI_TESTES_OPERACAO_MAIN.md) | Documento técnico auditado: CI_TESTES_OPERACAO_MAIN.md | 11734 | `757ce2fef533` |
| [`docs/INVENTARIO_ARQUIVOS_MAIN.md`](../docs/INVENTARIO_ARQUIVOS_MAIN.md) | Documento técnico auditado: INVENTARIO_ARQUIVOS_MAIN.md | 56951 | `a47a9d92170a` |
| [`docs/MAPA_COMPONENTES_CONFIGURACOES_MAIN.md`](../docs/MAPA_COMPONENTES_CONFIGURACOES_MAIN.md) | Documento técnico auditado: MAPA_COMPONENTES_CONFIGURACOES_MAIN.md | 30251 | `8351013a3099` |
| [`docs/OBSERVABILIDADE_DETALHADA_MAIN.md`](../docs/OBSERVABILIDADE_DETALHADA_MAIN.md) | Documento técnico auditado: OBSERVABILIDADE_DETALHADA_MAIN.md | 14266 | `94efc628a942` |
| [`docs/VERSOES_DEPENDENCIAS_MAIN.md`](../docs/VERSOES_DEPENDENCIAS_MAIN.md) | Documento técnico auditado: VERSOES_DEPENDENCIAS_MAIN.md | 41415 | `8fc5166f60e8` |
| [`docs/CATALOGO_MODULOS_APLICACAO_MAIN.md`](../docs/CATALOGO_MODULOS_APLICACAO_MAIN.md) | Catálogo de responsabilidades de módulos de aplicação | 30703 | `93181d413c41` |

## 17 · Arquivos de raiz, segurança e evidências

| Arquivo | Finalidade no projeto | Bytes | SHA (12) |
| --- | --- | ---: | --- |
| [`.gitignore`](../.gitignore) | Regras de arquivos não versionados | 471 | `cec687ad5cb4` |
| [`README.md`](../README.md) | Documentação do componente | 56350 | `9caf5772eee9` |
| [`assets/cj-bank-banner.jpg`](../assets/cj-bank-banner.jpg) | Recurso do projeto (consulte o arquivo fonte) | 4198 | `b38c6d0b990e` |
| [`evidence/.gitkeep`](../evidence/.gitkeep) | Marcador de pasta de evidências | 0 | `e69de29bb2d1` |
| [`security/README.md`](../security/README.md) | Documentação do componente | 9178 | `4e4f2a64bdce` |

## Procedimento de atualização

1. Atualize `main` com revisão de alterações.
2. Consulte a árvore Git: `git ls-tree -r -l main` (offline) ou Git Trees API.
3. Compare caminhos e SHAs; marque entradas novas/removidas.
4. Revalide Compose, requirements/locks, testes e os documentos de versões/arquitetura; não publique `.env`, chaves ou tokens.
