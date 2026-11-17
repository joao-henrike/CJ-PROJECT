# CJ-PROJECT — inventário integral dos arquivos versionados na `main`

> **Snapshot de árvore Git:** `b90dcaef49cb5a94ae4f3fbea7af58ece951e800`, capturado em 16/11/2026 após a publicação dos runbooks e páginas dos componentes. **381 arquivos** e **78 diretórios**, consulta Git Trees não truncada. O arquivo deste inventário terá um novo SHA quando este conteúdo for publicado: seu próprio blob na tabela é o do snapshot anterior à atualização.
>
> **Nível de evidência:** inventário integral de caminhos, tamanhos e SHAs Git; finalidade atribuída a partir da estrutura e dos principais códigos/configurações auditados. **Não significa leitura linha a linha de todos os arquivos, execução de containers ou homologação de produção.**

## Navegação técnica

- [Mapa de componentes, portas, redes e segredos](../../MAPA_COMPONENTES_CONFIGURACOES_MAIN.md)
- [Versões, imagens e dependências](../../VERSOES_DEPENDENCIAS_MAIN.md)
- [Catálogo de módulos de aplicação](../../CATALOGO_MODULOS_APLICACAO_MAIN.md)
- [Runbooks](../../runbooks/README.md) e [playbooks](../../playbooks/README.md)
- [Índice completo](../../README.md)

## Cobertura por área

| Área | Arquivos |
| --- | ---: |
| 01 · CI e atualização de dependências | 3 |
| 02 · APIs Python e biblioteca compartilhada | 133 |
| 03 · Aplicação web/frontend | 40 |
| 04 · Portal legado | 9 |
| 05 · Mobile Expo/React Native | 30 |
| 06 · Firewall, gateway e TLS | 6 |
| 07 · Autoscaler e gerador de carga | 10 |
| 08 · Infraestrutura Compose e bancos | 13 |
| 09 · Centralização de logs | 5 |
| 10 · Catálogo MITRE ATT&CK | 15 |
| 11 · Zabbix e agentes | 4 |
| 12 · Grafana e dashboards | 7 |
| 13 · Prometheus, Alertmanager e exporters | 8 |
| 14 · Kubernetes de referência | 9 |
| 15 · Operação e testes | 23 |
| 16 · Manuais, runbooks e playbooks | 58 |
| 17 · Raiz e segurança | 8 |
| **Total** | **381** |

## Convenções

- O tamanho é informado pela API Git em bytes; o SHA (12) identifica o blob, **não** valida o conteúdo dos containers.
- `infra/.env`, `infra/.local-ca/` e volumes Docker persistentes são locais/ignorados pelo Git e não entram na contagem.
- Para documentação rigorosa, siga os links dos caminhos abaixo e as páginas específicas de cada componente.

## 01 · CI e atualização de dependências

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`.github/dependabot.yml`](../../../.github/dependabot.yml) | Configuração de manutenção de dependências | 811 | `9aac9d15646e` |
| [`.github/workflows/ci.yml`](../../../.github/workflows/ci.yml) | Workflow GitHub Actions de CI | 27309 | `b39ebe27f4e7` |

| [`.github/README.md`](https://github.com/joao-henrike/CJ-PROJECT/blob/96ea8ab5cb453da3a569cdac5977caeaf1e63b42/.github/README.md) | Documentação GitHub Actions e Dependabot | 3213 | `80a3656647f8` |
## 02 · APIs Python e biblioteca compartilhada

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`apps/backend/.dockerignore`](../../../apps/backend/.dockerignore) | Artefato versionado: conferir uso nos arquivos e guias relacionados | 191 | `b221b2d60103` |
| [`apps/backend/accounts-api/accounts_api/__init__.py`](../../../apps/backend/accounts-api/accounts_api/__init__.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 112 | `682c39ae9685` |
| [`apps/backend/accounts-api/accounts_api/__main__.py`](../../../apps/backend/accounts-api/accounts_api/__main__.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 253 | `fec560ca6530` |
| [`apps/backend/accounts-api/accounts_api/admin.py`](../../../apps/backend/accounts-api/accounts_api/admin.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 18207 | `0cdb681dcb60` |
| [`apps/backend/accounts-api/accounts_api/banking_extras.py`](../../../apps/backend/accounts-api/accounts_api/banking_extras.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 33144 | `208a9bd7358a` |
| [`apps/backend/accounts-api/accounts_api/cards.py`](../../../apps/backend/accounts-api/accounts_api/cards.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 2224 | `a5ff976e4380` |
| [`apps/backend/accounts-api/accounts_api/domain.py`](../../../apps/backend/accounts-api/accounts_api/domain.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1854 | `cff1ac9b0b73` |
| [`apps/backend/accounts-api/accounts_api/main.py`](../../../apps/backend/accounts-api/accounts_api/main.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 3126 | `2110f26c9259` |
| [`apps/backend/accounts-api/accounts_api/metrics.py`](../../../apps/backend/accounts-api/accounts_api/metrics.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 544 | `bf585c5cfa56` |
| [`apps/backend/accounts-api/accounts_api/models.py`](../../../apps/backend/accounts-api/accounts_api/models.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 3690 | `ced0c0c75568` |
| [`apps/backend/accounts-api/accounts_api/params.py`](../../../apps/backend/accounts-api/accounts_api/params.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1887 | `eb7c26ed3915` |
| [`apps/backend/accounts-api/accounts_api/payloads.py`](../../../apps/backend/accounts-api/accounts_api/payloads.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1681 | `79fd49efeee2` |
| [`apps/backend/accounts-api/accounts_api/pix.py`](../../../apps/backend/accounts-api/accounts_api/pix.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 5204 | `c4e1946d09e4` |
| [`apps/backend/accounts-api/accounts_api/ports.py`](../../../apps/backend/accounts-api/accounts_api/ports.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 3424 | `a576b6b43adb` |
| [`apps/backend/accounts-api/accounts_api/presenters.py`](../../../apps/backend/accounts-api/accounts_api/presenters.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 3380 | `4726ef24fac8` |
| [`apps/backend/accounts-api/accounts_api/repositories.py`](../../../apps/backend/accounts-api/accounts_api/repositories.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 16006 | `ba31481d4ac2` |
| [`apps/backend/accounts-api/accounts_api/routes.py`](../../../apps/backend/accounts-api/accounts_api/routes.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 9300 | `fa46cb086be1` |
| [`apps/backend/accounts-api/accounts_api/services.py`](../../../apps/backend/accounts-api/accounts_api/services.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 12960 | `55cfdb5e167f` |
| [`apps/backend/accounts-api/accounts_api/settings.py`](../../../apps/backend/accounts-api/accounts_api/settings.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 277 | `4edb2bf45904` |
| [`apps/backend/accounts-api/Dockerfile`](../../../apps/backend/accounts-api/Dockerfile) | Instruções de build da imagem Docker | 968 | `9e130d41bf45` |
| [`apps/backend/accounts-api/pyproject.toml`](../../../apps/backend/accounts-api/pyproject.toml) | Qualidade Python: lint, tipos e testes | 260 | `4933a04b8ffa` |
| [`apps/backend/accounts-api/README.md`](../../../apps/backend/accounts-api/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 7328 | `6c790a3264e0` |
| [`apps/backend/accounts-api/requirements-dev.txt`](../../../apps/backend/accounts-api/requirements-dev.txt) | Requirements Python (pins ou dependências de desenvolvimento) | 239 | `4763330d502d` |
| [`apps/backend/accounts-api/requirements.txt`](../../../apps/backend/accounts-api/requirements.txt) | Requirements Python (pins ou dependências de desenvolvimento) | 931 | `7b8f864bdbbf` |
| [`apps/backend/accounts-api/tests/__init__.py`](../../../apps/backend/accounts-api/tests/__init__.py) | Teste unitário/integrado, golden vector ou fixture | 0 | `e69de29bb2d1` |
| [`apps/backend/accounts-api/tests/integration/__init__.py`](../../../apps/backend/accounts-api/tests/integration/__init__.py) | Teste unitário/integrado, golden vector ou fixture | 0 | `e69de29bb2d1` |
| [`apps/backend/accounts-api/tests/integration/conftest.py`](../../../apps/backend/accounts-api/tests/integration/conftest.py) | Teste unitário/integrado, golden vector ou fixture | 2272 | `c049e54b6336` |
| [`apps/backend/accounts-api/tests/integration/test_accounts.py`](../../../apps/backend/accounts-api/tests/integration/test_accounts.py) | Teste unitário/integrado, golden vector ou fixture | 10860 | `5c37ce46b1de` |
| [`apps/backend/accounts-api/tests/integration/test_hardening.py`](../../../apps/backend/accounts-api/tests/integration/test_hardening.py) | Teste unitário/integrado, golden vector ou fixture | 15818 | `b6743bcaa4ef` |
| [`apps/backend/accounts-api/tests/unit/__init__.py`](../../../apps/backend/accounts-api/tests/unit/__init__.py) | Teste unitário/integrado, golden vector ou fixture | 0 | `e69de29bb2d1` |
| [`apps/backend/accounts-api/tests/unit/fakes.py`](../../../apps/backend/accounts-api/tests/unit/fakes.py) | Teste unitário/integrado, golden vector ou fixture | 13111 | `0dbb45f758e0` |
| [`apps/backend/accounts-api/tests/unit/golden/accounts_golden.json`](../../../apps/backend/accounts-api/tests/unit/golden/accounts_golden.json) | Teste unitário/integrado, golden vector ou fixture | 5440 | `7b73b8171b48` |
| [`apps/backend/accounts-api/tests/unit/golden/README.md`](../../../apps/backend/accounts-api/tests/unit/golden/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 493 | `39378f65fc1a` |
| [`apps/backend/accounts-api/tests/unit/test_admin.py`](../../../apps/backend/accounts-api/tests/unit/test_admin.py) | Teste unitário/integrado, golden vector ou fixture | 4881 | `4dbf6f0050c9` |
| [`apps/backend/accounts-api/tests/unit/test_banking_extras.py`](../../../apps/backend/accounts-api/tests/unit/test_banking_extras.py) | Teste unitário/integrado, golden vector ou fixture | 1054 | `56a7372146be` |
| [`apps/backend/accounts-api/tests/unit/test_domain.py`](../../../apps/backend/accounts-api/tests/unit/test_domain.py) | Teste unitário/integrado, golden vector ou fixture | 889 | `dd65cc0b78be` |
| [`apps/backend/accounts-api/tests/unit/test_golden.py`](../../../apps/backend/accounts-api/tests/unit/test_golden.py) | Teste unitário/integrado, golden vector ou fixture | 2216 | `ef82a64720fd` |
| [`apps/backend/accounts-api/tests/unit/test_payloads_and_presenters.py`](../../../apps/backend/accounts-api/tests/unit/test_payloads_and_presenters.py) | Teste unitário/integrado, golden vector ou fixture | 5557 | `5f5bf5e1e48f` |
| [`apps/backend/accounts-api/tests/unit/test_pix.py`](../../../apps/backend/accounts-api/tests/unit/test_pix.py) | Teste unitário/integrado, golden vector ou fixture | 3955 | `87813bcf16d1` |
| [`apps/backend/accounts-api/tests/unit/test_services.py`](../../../apps/backend/accounts-api/tests/unit/test_services.py) | Teste unitário/integrado, golden vector ou fixture | 18990 | `185a07273ee4` |
| [`apps/backend/accounts-api/tests/unit/test_settings.py`](../../../apps/backend/accounts-api/tests/unit/test_settings.py) | Teste unitário/integrado, golden vector ou fixture | 1480 | `4b935c603eac` |
| [`apps/backend/accounts-api/tests/unit/test_sql_contract.py`](../../../apps/backend/accounts-api/tests/unit/test_sql_contract.py) | Teste unitário/integrado, golden vector ou fixture | 3421 | `9eccf86766ae` |
| [`apps/backend/auth-service/auth_service/__init__.py`](../../../apps/backend/auth-service/auth_service/__init__.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 94 | `b8084eeef7ce` |
| [`apps/backend/auth-service/auth_service/__main__.py`](../../../apps/backend/auth-service/auth_service/__main__.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 245 | `fc448776020b` |
| [`apps/backend/auth-service/auth_service/domain.py`](../../../apps/backend/auth-service/auth_service/domain.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1259 | `aaf6e4c2d874` |
| [`apps/backend/auth-service/auth_service/errors.py`](../../../apps/backend/auth-service/auth_service/errors.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 470 | `2db383e813f2` |
| [`apps/backend/auth-service/auth_service/google_client.py`](../../../apps/backend/auth-service/auth_service/google_client.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1973 | `c564dc328145` |
| [`apps/backend/auth-service/auth_service/google_oauth.py`](../../../apps/backend/auth-service/auth_service/google_oauth.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 2459 | `0138c98cb9d4` |
| [`apps/backend/auth-service/auth_service/main.py`](../../../apps/backend/auth-service/auth_service/main.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 3595 | `42c70a28bd9c` |
| [`apps/backend/auth-service/auth_service/metrics.py`](../../../apps/backend/auth-service/auth_service/metrics.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 883 | `238ea70e7b2b` |
| [`apps/backend/auth-service/auth_service/models.py`](../../../apps/backend/auth-service/auth_service/models.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1347 | `a96a9dc2a71a` |
| [`apps/backend/auth-service/auth_service/passwords.py`](../../../apps/backend/auth-service/auth_service/passwords.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 2356 | `bd1b1350670f` |
| [`apps/backend/auth-service/auth_service/payloads.py`](../../../apps/backend/auth-service/auth_service/payloads.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1508 | `f8fbbf8bac3d` |
| [`apps/backend/auth-service/auth_service/ports.py`](../../../apps/backend/auth-service/auth_service/ports.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 3070 | `3cca33dc20c2` |
| [`apps/backend/auth-service/auth_service/repositories.py`](../../../apps/backend/auth-service/auth_service/repositories.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 7880 | `2ea5304d28fd` |
| [`apps/backend/auth-service/auth_service/routes.py`](../../../apps/backend/auth-service/auth_service/routes.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 4176 | `962a1fe348be` |
| [`apps/backend/auth-service/auth_service/services.py`](../../../apps/backend/auth-service/auth_service/services.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 16651 | `8d723247fac9` |
| [`apps/backend/auth-service/auth_service/settings.py`](../../../apps/backend/auth-service/auth_service/settings.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1206 | `d656181e8235` |
| [`apps/backend/auth-service/Dockerfile`](../../../apps/backend/auth-service/Dockerfile) | Instruções de build da imagem Docker | 968 | `5b72cb492964` |
| [`apps/backend/auth-service/pyproject.toml`](../../../apps/backend/auth-service/pyproject.toml) | Qualidade Python: lint, tipos e testes | 255 | `dac4129b720a` |
| [`apps/backend/auth-service/README.md`](../../../apps/backend/auth-service/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 6686 | `a7b43a19382c` |
| [`apps/backend/auth-service/requirements-dev.txt`](../../../apps/backend/auth-service/requirements-dev.txt) | Requirements Python (pins ou dependências de desenvolvimento) | 239 | `4763330d502d` |
| [`apps/backend/auth-service/requirements.txt`](../../../apps/backend/auth-service/requirements.txt) | Requirements Python (pins ou dependências de desenvolvimento) | 986 | `754f565f62b0` |
| [`apps/backend/auth-service/tests/__init__.py`](../../../apps/backend/auth-service/tests/__init__.py) | Teste unitário/integrado, golden vector ou fixture | 0 | `e69de29bb2d1` |
| [`apps/backend/auth-service/tests/integration/__init__.py`](../../../apps/backend/auth-service/tests/integration/__init__.py) | Teste unitário/integrado, golden vector ou fixture | 0 | `e69de29bb2d1` |
| [`apps/backend/auth-service/tests/integration/conftest.py`](../../../apps/backend/auth-service/tests/integration/conftest.py) | Teste unitário/integrado, golden vector ou fixture | 2012 | `f7dc664b7185` |
| [`apps/backend/auth-service/tests/integration/test_auth.py`](../../../apps/backend/auth-service/tests/integration/test_auth.py) | Teste unitário/integrado, golden vector ou fixture | 6952 | `cfa8708c61af` |
| [`apps/backend/auth-service/tests/integration/test_contract.py`](../../../apps/backend/auth-service/tests/integration/test_contract.py) | Teste unitário/integrado, golden vector ou fixture | 7508 | `c7871dd34a4b` |
| [`apps/backend/auth-service/tests/integration/test_google_oauth.py`](../../../apps/backend/auth-service/tests/integration/test_google_oauth.py) | Teste unitário/integrado, golden vector ou fixture | 3760 | `fdebd5ba602f` |
| [`apps/backend/auth-service/tests/unit/__init__.py`](../../../apps/backend/auth-service/tests/unit/__init__.py) | Teste unitário/integrado, golden vector ou fixture | 0 | `e69de29bb2d1` |
| [`apps/backend/auth-service/tests/unit/fakes.py`](../../../apps/backend/auth-service/tests/unit/fakes.py) | Teste unitário/integrado, golden vector ou fixture | 10033 | `e7bdfff1fd88` |
| [`apps/backend/auth-service/tests/unit/golden/auth_golden.json`](../../../apps/backend/auth-service/tests/unit/golden/auth_golden.json) | Teste unitário/integrado, golden vector ou fixture | 119529 | `9192efa5a2c5` |
| [`apps/backend/auth-service/tests/unit/test_cpf.py`](../../../apps/backend/auth-service/tests/unit/test_cpf.py) | Teste unitário/integrado, golden vector ou fixture | 2240 | `1b51f18559a7` |
| [`apps/backend/auth-service/tests/unit/test_google_oauth.py`](../../../apps/backend/auth-service/tests/unit/test_google_oauth.py) | Teste unitário/integrado, golden vector ou fixture | 5057 | `df8b1021116d` |
| [`apps/backend/auth-service/tests/unit/test_passwords.py`](../../../apps/backend/auth-service/tests/unit/test_passwords.py) | Teste unitário/integrado, golden vector ou fixture | 3592 | `0555c005b805` |
| [`apps/backend/auth-service/tests/unit/test_services.py`](../../../apps/backend/auth-service/tests/unit/test_services.py) | Teste unitário/integrado, golden vector ou fixture | 22287 | `7a18dcbafdaa` |
| [`apps/backend/auth-service/tests/unit/test_settings.py`](../../../apps/backend/auth-service/tests/unit/test_settings.py) | Teste unitário/integrado, golden vector ou fixture | 3656 | `7bdbe88cbb88` |
| [`apps/backend/common/aurora_common/__init__.py`](../../../apps/backend/common/aurora_common/__init__.py) | Módulo reutilizado entre serviços FastAPI | 244 | `4f2881a6890a` |
| [`apps/backend/common/aurora_common/asgi.py`](../../../apps/backend/common/aurora_common/asgi.py) | Módulo reutilizado entre serviços FastAPI | 4672 | `0a1ab32cf4b9` |
| [`apps/backend/common/aurora_common/auth.py`](../../../apps/backend/common/aurora_common/auth.py) | Módulo reutilizado entre serviços FastAPI | 2102 | `dc57f566620e` |
| [`apps/backend/common/aurora_common/db.py`](../../../apps/backend/common/aurora_common/db.py) | Módulo reutilizado entre serviços FastAPI | 3925 | `4725292869cc` |
| [`apps/backend/common/aurora_common/dbcheck.py`](../../../apps/backend/common/aurora_common/dbcheck.py) | Módulo reutilizado entre serviços FastAPI | 1744 | `8a6ffcaf1292` |
| [`apps/backend/common/aurora_common/durations.py`](../../../apps/backend/common/aurora_common/durations.py) | Módulo reutilizado entre serviços FastAPI | 1654 | `c5dc5fd0ab08` |
| [`apps/backend/common/aurora_common/errors.py`](../../../apps/backend/common/aurora_common/errors.py) | Módulo reutilizado entre serviços FastAPI | 1744 | `105ca04375ac` |
| [`apps/backend/common/aurora_common/jsonlog.py`](../../../apps/backend/common/aurora_common/jsonlog.py) | Módulo reutilizado entre serviços FastAPI | 3255 | `2116ef945232` |
| [`apps/backend/common/aurora_common/metrics.py`](../../../apps/backend/common/aurora_common/metrics.py) | Módulo reutilizado entre serviços FastAPI | 2355 | `21fd7b6891b9` |
| [`apps/backend/common/aurora_common/netutil.py`](../../../apps/backend/common/aurora_common/netutil.py) | Módulo reutilizado entre serviços FastAPI | 1675 | `17937b2edd07` |
| [`apps/backend/common/aurora_common/runtime.py`](../../../apps/backend/common/aurora_common/runtime.py) | Módulo reutilizado entre serviços FastAPI | 1104 | `0ce1b18700c1` |
| [`apps/backend/common/aurora_common/security.py`](../../../apps/backend/common/aurora_common/security.py) | Módulo reutilizado entre serviços FastAPI | 5720 | `99125ab2e775` |
| [`apps/backend/common/aurora_common/settings.py`](../../../apps/backend/common/aurora_common/settings.py) | Módulo reutilizado entre serviços FastAPI | 1992 | `0033bd3097db` |
| [`apps/backend/common/aurora_common/timefmt.py`](../../../apps/backend/common/aurora_common/timefmt.py) | Módulo reutilizado entre serviços FastAPI | 587 | `b9d910f9e551` |
| [`apps/backend/common/aurora_common/validation.py`](../../../apps/backend/common/aurora_common/validation.py) | Módulo reutilizado entre serviços FastAPI | 960 | `b0e9e56a5d29` |
| [`apps/backend/common/aurora_common/web.py`](../../../apps/backend/common/aurora_common/web.py) | Módulo reutilizado entre serviços FastAPI | 3900 | `ac71616dcbcb` |
| [`apps/backend/common/aurora_testing/__init__.py`](../../../apps/backend/common/aurora_testing/__init__.py) | Módulo reutilizado entre serviços FastAPI | 394 | `999d01f95fe7` |
| [`apps/backend/common/aurora_testing/data.py`](../../../apps/backend/common/aurora_testing/data.py) | Módulo reutilizado entre serviços FastAPI | 1005 | `d4f2555814ca` |
| [`apps/backend/common/aurora_testing/metrics.py`](../../../apps/backend/common/aurora_testing/metrics.py) | Módulo reutilizado entre serviços FastAPI | 697 | `7a729a66d111` |
| [`apps/backend/common/aurora_testing/tokens.py`](../../../apps/backend/common/aurora_testing/tokens.py) | Módulo reutilizado entre serviços FastAPI | 1348 | `4203bc59b6de` |
| [`apps/backend/common/README.md`](../../../apps/backend/common/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 2677 | `d3445247de64` |
| [`apps/backend/common/tests/__init__.py`](../../../apps/backend/common/tests/__init__.py) | Teste unitário/integrado, golden vector ou fixture | 0 | `e69de29bb2d1` |
| [`apps/backend/common/tests/test_asgi.py`](../../../apps/backend/common/tests/test_asgi.py) | Teste unitário/integrado, golden vector ou fixture | 6174 | `9c9df307ad1a` |
| [`apps/backend/common/tests/test_dbcheck.py`](../../../apps/backend/common/tests/test_dbcheck.py) | Teste unitário/integrado, golden vector ou fixture | 2638 | `21a5b9067b94` |
| [`apps/backend/common/tests/test_jsonlog.py`](../../../apps/backend/common/tests/test_jsonlog.py) | Teste unitário/integrado, golden vector ou fixture | 3434 | `691a901805e0` |
| [`apps/backend/common/tests/test_packaging.py`](../../../apps/backend/common/tests/test_packaging.py) | Teste unitário/integrado, golden vector ou fixture | 7890 | `430089b43346` |
| [`apps/backend/common/tests/test_security.py`](../../../apps/backend/common/tests/test_security.py) | Teste unitário/integrado, golden vector ou fixture | 6711 | `54976ea91099` |
| [`apps/backend/common/tests/test_settings_loader.py`](../../../apps/backend/common/tests/test_settings_loader.py) | Teste unitário/integrado, golden vector ou fixture | 2350 | `e62870699183` |
| [`apps/backend/common/tests/test_testing_helpers.py`](../../../apps/backend/common/tests/test_testing_helpers.py) | Teste unitário/integrado, golden vector ou fixture | 2960 | `20f764ed3a38` |
| [`apps/backend/common/tests/test_utils.py`](../../../apps/backend/common/tests/test_utils.py) | Teste unitário/integrado, golden vector ou fixture | 6622 | `268f179f43a1` |
| [`apps/backend/Dockerfile.test`](../../../apps/backend/Dockerfile.test) | Instruções de build da imagem Docker | 787 | `6b4f7b6b7120` |
| [`apps/backend/payments-service/Dockerfile`](../../../apps/backend/payments-service/Dockerfile) | Instruções de build da imagem Docker | 996 | `7c3e5f3e055c` |
| [`apps/backend/payments-service/payments_service/__init__.py`](../../../apps/backend/payments-service/payments_service/__init__.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 139 | `3b83a83118b5` |
| [`apps/backend/payments-service/payments_service/__main__.py`](../../../apps/backend/payments-service/payments_service/__main__.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 265 | `653dfb8b67d0` |
| [`apps/backend/payments-service/payments_service/accounts_client.py`](../../../apps/backend/payments-service/payments_service/accounts_client.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1164 | `0f3c54df2d28` |
| [`apps/backend/payments-service/payments_service/main.py`](../../../apps/backend/payments-service/payments_service/main.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1881 | `700a58b77675` |
| [`apps/backend/payments-service/payments_service/metrics.py`](../../../apps/backend/payments-service/payments_service/metrics.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 526 | `89bda8a38283` |
| [`apps/backend/payments-service/payments_service/payloads.py`](../../../apps/backend/payments-service/payments_service/payloads.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1035 | `86ad28f16a13` |
| [`apps/backend/payments-service/payments_service/ports.py`](../../../apps/backend/payments-service/payments_service/ports.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 999 | `1e2217e48287` |
| [`apps/backend/payments-service/payments_service/routes.py`](../../../apps/backend/payments-service/payments_service/routes.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 1116 | `2d79f0957f1e` |
| [`apps/backend/payments-service/payments_service/services.py`](../../../apps/backend/payments-service/payments_service/services.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 3360 | `02d8aa576534` |
| [`apps/backend/payments-service/payments_service/settings.py`](../../../apps/backend/payments-service/payments_service/settings.py) | Implementação FastAPI: regra, rota, integração, autenticação ou persistência | 528 | `617ddd3e09d7` |
| [`apps/backend/payments-service/pyproject.toml`](../../../apps/backend/payments-service/pyproject.toml) | Qualidade Python: lint, tipos e testes | 248 | `2ed7d75ea1c3` |
| [`apps/backend/payments-service/README.md`](../../../apps/backend/payments-service/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 6067 | `2ed0fb2149ba` |
| [`apps/backend/payments-service/requirements-dev.txt`](../../../apps/backend/payments-service/requirements-dev.txt) | Requirements Python (pins ou dependências de desenvolvimento) | 239 | `4763330d502d` |
| [`apps/backend/payments-service/requirements.txt`](../../../apps/backend/payments-service/requirements.txt) | Requirements Python (pins ou dependências de desenvolvimento) | 720 | `8c39f24a0ebe` |
| [`apps/backend/payments-service/tests/__init__.py`](../../../apps/backend/payments-service/tests/__init__.py) | Teste unitário/integrado, golden vector ou fixture | 0 | `e69de29bb2d1` |
| [`apps/backend/payments-service/tests/integration/__init__.py`](../../../apps/backend/payments-service/tests/integration/__init__.py) | Teste unitário/integrado, golden vector ou fixture | 0 | `e69de29bb2d1` |
| [`apps/backend/payments-service/tests/integration/test_payments_http.py`](../../../apps/backend/payments-service/tests/integration/test_payments_http.py) | Teste unitário/integrado, golden vector ou fixture | 8279 | `bf59b8ac1795` |
| [`apps/backend/payments-service/tests/unit/__init__.py`](../../../apps/backend/payments-service/tests/unit/__init__.py) | Teste unitário/integrado, golden vector ou fixture | 0 | `e69de29bb2d1` |
| [`apps/backend/payments-service/tests/unit/test_payments.py`](../../../apps/backend/payments-service/tests/unit/test_payments.py) | Teste unitário/integrado, golden vector ou fixture | 10057 | `c11ff84435f9` |
| [`apps/backend/payments-service/tests/unit/test_settings.py`](../../../apps/backend/payments-service/tests/unit/test_settings.py) | Teste unitário/integrado, golden vector ou fixture | 1592 | `725627a9b897` |
| [`apps/backend/pyproject.toml`](../../../apps/backend/pyproject.toml) | Qualidade Python: lint, tipos e testes | 1093 | `9e1ec554d021` |
| [`apps/backend/README.md`](../../../apps/backend/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 47410 | `1c4ebd657306` |
| [`apps/backend/requirements-test.txt`](../../../apps/backend/requirements-test.txt) | Requirements Python (pins ou dependências de desenvolvimento) | 131 | `25dce4b7e6b7` |
| [`apps/backend/run-tests.sh`](../../../apps/backend/run-tests.sh) | Artefato versionado: conferir uso nos arquivos e guias relacionados | 1798 | `772c49059970` |

## 03 · Aplicação web/frontend

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`apps/frontend/Dockerfile`](../../../apps/frontend/Dockerfile) | Instruções de build da imagem Docker | 495 | `78658b3342f6` |
| [`apps/frontend/package-lock.json`](../../../apps/frontend/package-lock.json) | Resolução travada de dependências npm diretas/transitivas | 30792 | `eeb1dab2eb36` |
| [`apps/frontend/package.json`](../../../apps/frontend/package.json) | Pacote npm: scripts, versões e faixas | 312 | `6aee57cc85c6` |
| [`apps/frontend/public/admin.html`](../../../apps/frontend/public/admin.html) | Tela HTML servida pelo frontend Express | 8038 | `924954013d6a` |
| [`apps/frontend/public/app.html`](../../../apps/frontend/public/app.html) | Tela HTML servida pelo frontend Express | 19908 | `a1f35e472e65` |
| [`apps/frontend/public/app.js`](../../../apps/frontend/public/app.js) | Interação de tela web, DOM, API ou animações | 1679 | `b3e4ddeb8d74` |
| [`apps/frontend/public/assets/css/admin.css`](../../../apps/frontend/public/assets/css/admin.css) | Estilos da interface web | 8573 | `9e55c0a20c78` |
| [`apps/frontend/public/assets/css/cadastro.css`](../../../apps/frontend/public/assets/css/cadastro.css) | Estilos da interface web | 19370 | `77d0e6d71780` |
| [`apps/frontend/public/assets/css/conta.css`](../../../apps/frontend/public/assets/css/conta.css) | Estilos da interface web | 31221 | `65cffc01c7ce` |
| [`apps/frontend/public/assets/css/dashboard.css`](../../../apps/frontend/public/assets/css/dashboard.css) | Estilos da interface web | 32364 | `d0006d2c12b3` |
| [`apps/frontend/public/assets/css/login.css`](../../../apps/frontend/public/assets/css/login.css) | Estilos da interface web | 21432 | `8c5899d1b400` |
| [`apps/frontend/public/assets/css/motion.css`](../../../apps/frontend/public/assets/css/motion.css) | Estilos da interface web | 8817 | `f6f54be532e1` |
| [`apps/frontend/public/assets/css/pagamentos.css`](../../../apps/frontend/public/assets/css/pagamentos.css) | Estilos da interface web | 40680 | `71c9b3599645` |
| [`apps/frontend/public/assets/css/perfil.css`](../../../apps/frontend/public/assets/css/perfil.css) | Estilos da interface web | 23924 | `62eeadb8782a` |
| [`apps/frontend/public/assets/css/pix.css`](../../../apps/frontend/public/assets/css/pix.css) | Estilos da interface web | 27937 | `343b7d269e8e` |
| [`apps/frontend/public/assets/css/transferencias.css`](../../../apps/frontend/public/assets/css/transferencias.css) | Estilos da interface web | 29096 | `9e3e1a9659fa` |
| [`apps/frontend/public/assets/images/logo.png`](../../../apps/frontend/public/assets/images/logo.png) | Artefato versionado: conferir uso nos arquivos e guias relacionados | 862538 | `b03a7a5355c4` |
| [`apps/frontend/public/assets/js/admin.js`](../../../apps/frontend/public/assets/js/admin.js) | Interação de tela web, DOM, API ou animações | 10571 | `b90cb326f852` |
| [`apps/frontend/public/assets/js/cadastro.js`](../../../apps/frontend/public/assets/js/cadastro.js) | Interação de tela web, DOM, API ou animações | 6812 | `1321d719b7bf` |
| [`apps/frontend/public/assets/js/conta.js`](../../../apps/frontend/public/assets/js/conta.js) | Interação de tela web, DOM, API ou animações | 15112 | `06a137808dd6` |
| [`apps/frontend/public/assets/js/dashboard.js`](../../../apps/frontend/public/assets/js/dashboard.js) | Interação de tela web, DOM, API ou animações | 23346 | `eea87576aad8` |
| [`apps/frontend/public/assets/js/login.js`](../../../apps/frontend/public/assets/js/login.js) | Interação de tela web, DOM, API ou animações | 6396 | `c34bd87003ef` |
| [`apps/frontend/public/assets/js/motion.js`](../../../apps/frontend/public/assets/js/motion.js) | Interação de tela web, DOM, API ou animações | 4093 | `651c4d2202eb` |
| [`apps/frontend/public/assets/js/pagamentos.js`](../../../apps/frontend/public/assets/js/pagamentos.js) | Interação de tela web, DOM, API ou animações | 10246 | `83e10abd8db3` |
| [`apps/frontend/public/assets/js/perfil.js`](../../../apps/frontend/public/assets/js/perfil.js) | Interação de tela web, DOM, API ou animações | 30616 | `34692497c31d` |
| [`apps/frontend/public/assets/js/pix.js`](../../../apps/frontend/public/assets/js/pix.js) | Interação de tela web, DOM, API ou animações | 15114 | `9a148fdc4f23` |
| [`apps/frontend/public/assets/js/transferencias.js`](../../../apps/frontend/public/assets/js/transferencias.js) | Interação de tela web, DOM, API ou animações | 11614 | `d9c0e47e6950` |
| [`apps/frontend/public/cadastro.html`](../../../apps/frontend/public/cadastro.html) | Tela HTML servida pelo frontend Express | 12679 | `b71807da9732` |
| [`apps/frontend/public/conta.html`](../../../apps/frontend/public/conta.html) | Tela HTML servida pelo frontend Express | 21906 | `b3bb704f7651` |
| [`apps/frontend/public/dashboard.html`](../../../apps/frontend/public/dashboard.html) | Tela HTML servida pelo frontend Express | 10229 | `fa59148b03a7` |
| [`apps/frontend/public/index.html`](../../../apps/frontend/public/index.html) | Tela HTML servida pelo frontend Express | 48609 | `78eba007f303` |
| [`apps/frontend/public/login.html`](../../../apps/frontend/public/login.html) | Tela HTML servida pelo frontend Express | 10844 | `2d561f5beb38` |
| [`apps/frontend/public/pagamentos.html`](../../../apps/frontend/public/pagamentos.html) | Tela HTML servida pelo frontend Express | 22039 | `cf6484615f3a` |
| [`apps/frontend/public/perfil.html`](../../../apps/frontend/public/perfil.html) | Tela HTML servida pelo frontend Express | 15980 | `f7c0fea44242` |
| [`apps/frontend/public/pix.html`](../../../apps/frontend/public/pix.html) | Tela HTML servida pelo frontend Express | 26581 | `17e5487c25d5` |
| [`apps/frontend/public/styles.css`](../../../apps/frontend/public/styles.css) | Estilos da interface web | 4808 | `a747f7ce9c8c` |
| [`apps/frontend/public/transferencias.html`](../../../apps/frontend/public/transferencias.html) | Tela HTML servida pelo frontend Express | 23411 | `763f61a6eb37` |
| [`apps/frontend/README.md`](../../../apps/frontend/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 10101 | `d59816386119` |
| [`apps/frontend/server.js`](../../../apps/frontend/server.js) | Servidor Express, health, assets estáticos e métricas | 1863 | `41f45cb82138` |

| [`apps/frontend/PAGINAS_E_CONTRATOS.md`](../../../apps/frontend/PAGINAS_E_CONTRATOS.md) | Manual detalhado de páginas, CSS, JS e APIs do frontend | 7387 | `bff8f20c0411` |
## 04 · Portal legado

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`apps/portal/Dockerfile`](../../../apps/portal/Dockerfile) | Instruções de build da imagem Docker | 240 | `04e6cbf36675` |
| [`apps/portal/package-lock.json`](../../../apps/portal/package-lock.json) | Resolução travada de dependências npm diretas/transitivas | 30788 | `cdca192e387d` |
| [`apps/portal/package.json`](../../../apps/portal/package.json) | Pacote npm: scripts, versões e faixas | 310 | `89e1a4c62c03` |
| [`apps/portal/public/app.html`](../../../apps/portal/public/app.html) | Artefato versionado: conferir uso nos arquivos e guias relacionados | 19782 | `43b384548246` |
| [`apps/portal/public/app.js`](../../../apps/portal/public/app.js) | Artefato versionado: conferir uso nos arquivos e guias relacionados | 19138 | `0ddebf825d89` |
| [`apps/portal/public/index.html`](../../../apps/portal/public/index.html) | Artefato versionado: conferir uso nos arquivos e guias relacionados | 10060 | `e0ed74ce0ed4` |
| [`apps/portal/public/styles.css`](../../../apps/portal/public/styles.css) | Artefato versionado: conferir uso nos arquivos e guias relacionados | 4808 | `a747f7ce9c8c` |
| [`apps/portal/README.md`](../../../apps/portal/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 1487 | `f56a7e49ba87` |
| [`apps/portal/server.js`](../../../apps/portal/server.js) | Artefato versionado: conferir uso nos arquivos e guias relacionados | 1861 | `d2719364a0c4` |

## 05 · Mobile Expo/React Native

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`apps/mobile/.dockerignore`](../../../apps/mobile/.dockerignore) | Manifesto/configuração Expo, EAS, build ou startup | 61 | `107eb5e2bdc8` |
| [`apps/mobile/api-endpoint.js`](../../../apps/mobile/api-endpoint.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 748 | `44f601f31438` |
| [`apps/mobile/App.js`](../../../apps/mobile/App.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 46293 | `8aab56857a75` |
| [`apps/mobile/app.json`](../../../apps/mobile/app.json) | Manifesto/configuração Expo, EAS, build ou startup | 903 | `cfbe4903ea7a` |
| [`apps/mobile/assets/cj-bank-banner.base64.json`](../../../apps/mobile/assets/cj-bank-banner.base64.json) | Manifesto/configuração Expo, EAS, build ou startup | 5616 | `ffe6b0061986` |
| [`apps/mobile/banking-logic.js`](../../../apps/mobile/banking-logic.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 3839 | `9d159878e65c` |
| [`apps/mobile/components.js`](../../../apps/mobile/components.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 4568 | `908749eff29a` |
| [`apps/mobile/design-system.js`](../../../apps/mobile/design-system.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 1073 | `ed43029c8e87` |
| [`apps/mobile/Dockerfile`](../../../apps/mobile/Dockerfile) | Instruções de build da imagem Docker | 236 | `05df8cc4b2f3` |
| [`apps/mobile/eas.json`](../../../apps/mobile/eas.json) | Manifesto/configuração Expo, EAS, build ou startup | 411 | `ef9559088dfd` |
| [`apps/mobile/formatting.js`](../../../apps/mobile/formatting.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 170 | `7fe52de6eda6` |
| [`apps/mobile/nfc-api.js`](../../../apps/mobile/nfc-api.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 116 | `007a83f88dbb` |
| [`apps/mobile/nfc-api.web.js`](../../../apps/mobile/nfc-api.web.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 664 | `4fa08d4fc483` |
| [`apps/mobile/package-lock.json`](../../../apps/mobile/package-lock.json) | Resolução travada de dependências npm diretas/transitivas | 231582 | `e9c325d14bd9` |
| [`apps/mobile/package.json`](../../../apps/mobile/package.json) | Pacote npm: scripts, versões e faixas | 1126 | `07464292427c` |
| [`apps/mobile/plugins/withCjNetworkSecurity.js`](../../../apps/mobile/plugins/withCjNetworkSecurity.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 2107 | `0f674430e829` |
| [`apps/mobile/README.md`](../../../apps/mobile/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 3636 | `4310a4f9ed1d` |
| [`apps/mobile/session-store.js`](../../../apps/mobile/session-store.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 162 | `77257738e83f` |
| [`apps/mobile/session-store.web.js`](../../../apps/mobile/session-store.web.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 1054 | `c2f49fda7675` |
| [`apps/mobile/start-expo.sh`](../../../apps/mobile/start-expo.sh) | Manifesto/configuração Expo, EAS, build ou startup | 106 | `0aee40b6027c` |
| [`apps/mobile/styles.js`](../../../apps/mobile/styles.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 20039 | `9544b01928f1` |
| [`apps/mobile/test/banking-logic.test.cjs`](../../../apps/mobile/test/banking-logic.test.cjs) | Contrato/teste automatizado do aplicativo Expo | 5662 | `ecebc5b59766` |
| [`apps/mobile/test/mobile-https-contract.test.cjs`](../../../apps/mobile/test/mobile-https-contract.test.cjs) | Contrato/teste automatizado do aplicativo Expo | 3660 | `049e401b2f97` |
| [`apps/mobile/vendor/deepmerge/index.d.ts`](../../../apps/mobile/vendor/deepmerge/index.d.ts) | Dependência local vendorizada e seus testes/licenças | 837 | `8ce7636acc40` |
| [`apps/mobile/vendor/deepmerge/index.js`](../../../apps/mobile/vendor/deepmerge/index.js) | Dependência local vendorizada e seus testes/licenças | 3104 | `c7afaf02c6d7` |
| [`apps/mobile/vendor/deepmerge/LICENSE.txt`](../../../apps/mobile/vendor/deepmerge/LICENSE.txt) | Dependência local vendorizada e seus testes/licenças | 1116 | `500307871834` |
| [`apps/mobile/vendor/deepmerge/package.json`](../../../apps/mobile/vendor/deepmerge/package.json) | Pacote npm: scripts, versões e faixas | 460 | `015eb46af21b` |
| [`apps/mobile/vendor/deepmerge/README.md`](../../../apps/mobile/vendor/deepmerge/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 731 | `c052ed1946f1` |
| [`apps/mobile/vendor/deepmerge/test/security.test.cjs`](../../../apps/mobile/vendor/deepmerge/test/security.test.cjs) | Dependência local vendorizada e seus testes/licenças | 1567 | `70d697581a8f` |
| [`apps/mobile/web-fonts.js`](../../../apps/mobile/web-fonts.js) | Módulo de interface, HTTPS, sessão, NFC ou design mobile | 579 | `a98a49b77005` |

## 06 · Firewall, gateway e TLS

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`apps/firewall/nginx.conf`](../../../apps/firewall/nginx.conf) | Nginx: escuta, proxy, cabeçalhos, limites e roteamento | 4892 | `bd78a64b8c76` |
| [`apps/firewall/README.md`](../../../apps/firewall/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 5106 | `b546ad620ea6` |
| [`apps/gateway/nginx.conf`](../../../apps/gateway/nginx.conf) | Nginx: escuta, proxy, cabeçalhos, limites e roteamento | 5356 | `b94072f06a54` |
| [`apps/gateway/README.md`](../../../apps/gateway/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 3302 | `651913950b6e` |
| [`apps/tls-edge/nginx.conf`](../../../apps/tls-edge/nginx.conf) | Nginx: escuta, proxy, cabeçalhos, limites e roteamento | 1681 | `e9abd6d2bccf` |
| [`apps/tls-edge/README.md`](../../../apps/tls-edge/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 2650 | `bd965d390c1d` |

## 07 · Autoscaler e gerador de carga

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`apps/autoscaler/Dockerfile`](../../../apps/autoscaler/Dockerfile) | Instruções de build da imagem Docker | 525 | `89c0bf8eca32` |
| [`apps/autoscaler/index.js`](../../../apps/autoscaler/index.js) | Autoscaler opcional por métrica Prometheus e Docker socket | 5896 | `5169de3c288e` |
| [`apps/autoscaler/package-lock.json`](../../../apps/autoscaler/package-lock.json) | Resolução travada de dependências npm diretas/transitivas | 183 | `b0036d3338fe` |
| [`apps/autoscaler/package.json`](../../../apps/autoscaler/package.json) | Pacote npm: scripts, versões e faixas | 248 | `85e1da81e1e3` |
| [`apps/autoscaler/README.md`](../../../apps/autoscaler/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 2328 | `ec7ab8f8077e` |
| [`apps/load-generator/Dockerfile`](../../../apps/load-generator/Dockerfile) | Instruções de build da imagem Docker | 205 | `29fad450df92` |
| [`apps/load-generator/index.js`](../../../apps/load-generator/index.js) | Carga sintética e operações fictícias no ledger | 3977 | `1b9ba126aee0` |
| [`apps/load-generator/package-lock.json`](../../../apps/load-generator/package-lock.json) | Resolução travada de dependências npm diretas/transitivas | 191 | `8b2c24c2894f` |
| [`apps/load-generator/package.json`](../../../apps/load-generator/package.json) | Pacote npm: scripts, versões e faixas | 304 | `d0b6fb6e1c75` |
| [`apps/load-generator/README.md`](../../../apps/load-generator/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 2679 | `98dbca8afdf9` |

## 08 · Infraestrutura Compose e bancos

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`db/healthcheck.sh`](../../../db/healthcheck.sh) | Script DB: healthcheck, inicialização ou usuários de banco | 359 | `6ddc8bdc2a09` |
| [`db/mariadb/001_schema.sql`](../../../db/mariadb/001_schema.sql) | Esquema, tabela, índice ou permissão MariaDB | 11655 | `650a2f14d6f0` |
| [`db/mariadb/002_app_role.sh`](../../../db/mariadb/002_app_role.sh) | Script DB: healthcheck, inicialização ou usuários de banco | 1059 | `a878cc2ee04b` |
| [`db/mariadb/003_zabbix_monitor.sh`](../../../db/mariadb/003_zabbix_monitor.sh) | Script DB: healthcheck, inicialização ou usuários de banco | 977 | `3f672a20e8c6` |
| [`db/mariadb/004_staff_admin.sql`](../../../db/mariadb/004_staff_admin.sql) | Esquema, tabela, índice ou permissão MariaDB | 2628 | `f42a0a1c9ebc` |
| [`db/mariadb/README.md`](../../../db/mariadb/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 4397 | `1ee8cf7fa061` |
| [`db/README.md`](../../../db/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 3250 | `5139c59a55cf` |
| [`infra/.env.example`](../../../infra/.env.example) | Modelo de variáveis e segredos, sem valores de execução | 4241 | `d1ce14ad90b4` |
| [`infra/docker-compose.https.yml`](../../../infra/docker-compose.https.yml) | Compose: serviços, redes, volumes, perfis e/ou overlays | 1454 | `ef8aa2a1b627` |
| [`infra/docker-compose.security.yml`](../../../infra/docker-compose.security.yml) | Compose: serviços, redes, volumes, perfis e/ou overlays | 5152 | `a22e03b5c401` |
| [`infra/docker-compose.test.yml`](../../../infra/docker-compose.test.yml) | Compose: serviços, redes, volumes, perfis e/ou overlays | 1394 | `8aa2dad0c88b` |
| [`infra/docker-compose.yml`](../../../infra/docker-compose.yml) | Compose: serviços, redes, volumes, perfis e/ou overlays | 18276 | `d773635a198f` |
| [`infra/README.md`](../../../infra/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 5519 | `ebf566cb5308` |

## 09 · Centralização de logs

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`logging/alloy/config.alloy`](../../../logging/alloy/config.alloy) | Pipeline de logs Docker/Alloy ou configuração Loki | 1356 | `9fb6561fb009` |
| [`logging/alloy/README.md`](../../../logging/alloy/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 3596 | `0cb9cd13420a` |
| [`logging/loki/loki-config.yml`](../../../logging/loki/loki-config.yml) | Pipeline de logs Docker/Alloy ou configuração Loki | 864 | `8a1bc5d4bdf6` |
| [`logging/loki/README.md`](../../../logging/loki/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 4787 | `ba88eb480992` |
| [`logging/README.md`](../../../logging/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 1217 | `9842f8dc6b5f` |

## 10 · Catálogo MITRE ATT&CK

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`monitoring/mitre/alert-technique-mapping.yml`](../../../monitoring/mitre/alert-technique-mapping.yml) | Receptor, regras, correlação e dados de evidência MITRE | 6623 | `4f75767a001b` |
| [`monitoring/mitre/compose.mitre.yml`](../../../monitoring/mitre/compose.mitre.yml) | Receptor, regras, correlação e dados de evidência MITRE | 780 | `5f05817b6b69` |
| [`monitoring/mitre/compose.mitre.yml.bak`](../../../monitoring/mitre/compose.mitre.yml.bak) | Receptor, regras, correlação e dados de evidência MITRE | 637 | `39890b4d5da2` |
| [`monitoring/mitre/data/enterprise-attack-19.2.json`](../../../monitoring/mitre/data/enterprise-attack-19.2.json) | Dados STIX MITRE ATT&CK versionados; não é serviço | 53835637 | `8b8a9c8cc9e5` |
| [`monitoring/mitre/data/version.txt`](../../../monitoring/mitre/data/version.txt) | Dados STIX MITRE ATT&CK versionados; não é serviço | 190 | `7dbce2b8defd` |
| [`monitoring/mitre/inventory.yml`](../../../monitoring/mitre/inventory.yml) | Receptor, regras, correlação e dados de evidência MITRE | 6352 | `4b91be010736` |
| [`monitoring/mitre/output/events.jsonl`](../../../monitoring/mitre/output/events.jsonl) | Receptor, regras, correlação e dados de evidência MITRE | 11147 | `a4feba0cce2e` |
| [`monitoring/mitre/output/techniques-platform-filtered.json`](../../../monitoring/mitre/output/techniques-platform-filtered.json) | Receptor, regras, correlação e dados de evidência MITRE | 1852096 | `c5eabb755686` |
| [`monitoring/mitre/output/techniques-with-detection-strategy.json`](../../../monitoring/mitre/output/techniques-with-detection-strategy.json) | Receptor, regras, correlação e dados de evidência MITRE | 1852096 | `c5eabb755686` |
| [`monitoring/mitre/output/techniques-without-detection-strategy.json`](../../../monitoring/mitre/output/techniques-without-detection-strategy.json) | Receptor, regras, correlação e dados de evidência MITRE | 2 | `0637a088a01e` |
| [`monitoring/mitre/README.md`](../../../monitoring/mitre/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 4369 | `3f70e600dd4a` |
| [`monitoring/mitre/receiver/app.py`](../../../monitoring/mitre/receiver/app.py) | Receptor, regras, correlação e dados de evidência MITRE | 4491 | `7747ef3cd416` |
| [`monitoring/mitre/receiver/Dockerfile`](../../../monitoring/mitre/receiver/Dockerfile) | Instruções de build da imagem Docker | 207 | `941560cb9ab9` |
| [`monitoring/mitre/receiver/requirements.txt`](../../../monitoring/mitre/receiver/requirements.txt) | Requirements Python (pins ou dependências de desenvolvimento) | 33 | `cbbf4c212ce2` |
| [`monitoring/mitre/scripts/process_attack.py`](../../../monitoring/mitre/scripts/process_attack.py) | Receptor, regras, correlação e dados de evidência MITRE | 6427 | `c69db0afe8fa` |

## 11 · Zabbix e agentes

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`monitoring/zabbix/bootstrap.py`](../../../monitoring/zabbix/bootstrap.py) | Zabbix: bootstrap de host/usuário/template e regras | 11184 | `843c99a1c34c` |
| [`monitoring/zabbix/README.md`](../../../monitoring/zabbix/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 5669 | `36a10169cd5a` |
| [`monitoring/zabbix/templates/template_db_mysql_agent2.yaml`](../../../monitoring/zabbix/templates/template_db_mysql_agent2.yaml) | Zabbix: bootstrap de host/usuário/template e regras | 70636 | `3c761de41fd9` |
| [`monitoring/zabbix/templates/template_db_postgresql_agent2.yaml`](../../../monitoring/zabbix/templates/template_db_postgresql_agent2.yaml) | Zabbix: bootstrap de host/usuário/template e regras | 102817 | `f1f3066e79d6` |

## 12 · Grafana e dashboards

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`monitoring/grafana/provisioning/dashboards/dashboards.yml`](../../../monitoring/grafana/provisioning/dashboards/dashboards.yml) | Provisioning Grafana: datasources, plugins e dashboards | 238 | `6cff58c1c053` |
| [`monitoring/grafana/provisioning/dashboards/json/disponibilidade-servicos.json`](../../../monitoring/grafana/provisioning/dashboards/json/disponibilidade-servicos.json) | Dashboard Grafana versionado com painéis e queries | 35544 | `aa8e720d3233` |
| [`monitoring/grafana/provisioning/dashboards/json/overview.json`](../../../monitoring/grafana/provisioning/dashboards/json/overview.json) | Dashboard Grafana versionado com painéis e queries | 6804 | `a37bd0f9a455` |
| [`monitoring/grafana/provisioning/dashboards/json/transacoes-bancarias.json`](../../../monitoring/grafana/provisioning/dashboards/json/transacoes-bancarias.json) | Dashboard Grafana versionado com painéis e queries | 28922 | `8c83a8836589` |
| [`monitoring/grafana/provisioning/datasources/datasources.yml`](../../../monitoring/grafana/provisioning/datasources/datasources.yml) | Provisioning Grafana: datasources, plugins e dashboards | 765 | `dc01ecf72116` |
| [`monitoring/grafana/provisioning/plugins/zabbix.yml`](../../../monitoring/grafana/provisioning/plugins/zabbix.yml) | Provisioning Grafana: datasources, plugins e dashboards | 92 | `284f9c29abd8` |
| [`monitoring/grafana/README.md`](../../../monitoring/grafana/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 5177 | `3c9830fc28c5` |

## 13 · Prometheus, Alertmanager e exporters

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`monitoring/alertmanager/alertmanager.yml`](../../../monitoring/alertmanager/alertmanager.yml) | Monitoramento: métricas, alerts ou exporters | 821 | `19b030d94c2a` |
| [`monitoring/alertmanager/alertmanager.yml.bak`](../../../monitoring/alertmanager/alertmanager.yml.bak) | Monitoramento: métricas, alerts ou exporters | 938 | `255ea50bd021` |
| [`monitoring/alertmanager/README.md`](../../../monitoring/alertmanager/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 3093 | `9e5711fc3cb5` |
| [`monitoring/exporters/README.md`](../../../monitoring/exporters/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 3513 | `6511d5ffb0c3` |
| [`monitoring/prometheus/alert-rules.yml`](../../../monitoring/prometheus/alert-rules.yml) | Monitoramento: métricas, alerts ou exporters | 3460 | `6f2d5d395390` |
| [`monitoring/prometheus/prometheus.yml`](../../../monitoring/prometheus/prometheus.yml) | Monitoramento: métricas, alerts ou exporters | 1460 | `c784bbaf5a94` |
| [`monitoring/prometheus/README.md`](../../../monitoring/prometheus/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 3744 | `c0a22ee27c60` |
| [`monitoring/README.md`](../../../monitoring/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 33071 | `7c6ba606ce47` |

## 14 · Kubernetes de referência

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`k8s/00-namespace.yaml`](../../../k8s/00-namespace.yaml) | Manifesto Kubernetes de referência; validar placeholders e dependências | 62 | `f08812441de3` |
| [`k8s/01-secrets.example.yaml`](../../../k8s/01-secrets.example.yaml) | Manifesto Kubernetes de referência; validar placeholders e dependências | 739 | `1b01e5e01cbc` |
| [`k8s/02-configmap.yaml`](../../../k8s/02-configmap.yaml) | Manifesto Kubernetes de referência; validar placeholders e dependências | 308 | `ca36b1d39b98` |
| [`k8s/03-mariadb.yaml`](../../../k8s/03-mariadb.yaml) | Manifesto Kubernetes de referência; validar placeholders e dependências | 2206 | `74d9d35c5b52` |
| [`k8s/04-backend-services.yaml`](../../../k8s/04-backend-services.yaml) | Manifesto Kubernetes de referência; validar placeholders e dependências | 5931 | `292d8ee95f87` |
| [`k8s/05-frontend.yaml`](../../../k8s/05-frontend.yaml) | Manifesto Kubernetes de referência; validar placeholders e dependências | 1171 | `dc53c039b0d1` |
| [`k8s/06-ingress.yaml`](../../../k8s/06-ingress.yaml) | Manifesto Kubernetes de referência; validar placeholders e dependências | 1196 | `e1766c23bdee` |
| [`k8s/07-pix-ingress.yaml`](../../../k8s/07-pix-ingress.yaml) | Manifesto Kubernetes de referência; validar placeholders e dependências | 606 | `30d525ede5f6` |
| [`k8s/README.md`](../../../k8s/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 3238 | `0b5f11217bab` |

## 15 · Operação e testes

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`scripts/admin-grant-role.sh`](../../../scripts/admin-grant-role.sh) | Script operacional, migração, diagnóstico ou teste | 901 | `0908ae13557f` |
| [`scripts/admin-revoke-role.sh`](../../../scripts/admin-revoke-role.sh) | Script operacional, migração, diagnóstico ou teste | 819 | `78da70373d2c` |
| [`scripts/check-grafana-dashboards.py`](../../../scripts/check-grafana-dashboards.py) | Script operacional, migração, diagnóstico ou teste | 2044 | `736fc633a689` |
| [`scripts/dev-ca.sh`](../../../scripts/dev-ca.sh) | Script operacional, migração, diagnóstico ou teste | 2713 | `c9801ce93e62` |
| [`scripts/golden/generate_golden_vectors.js`](../../../scripts/golden/generate_golden_vectors.js) | Script operacional, migração, diagnóstico ou teste | 5785 | `0d0be005b2f2` |
| [`scripts/migrate-admin.sh`](../../../scripts/migrate-admin.sh) | Script operacional, migração, diagnóstico ou teste | 410 | `5ca004eb50be` |
| [`scripts/migrate-db.sh`](../../../scripts/migrate-db.sh) | Script operacional, migração, diagnóstico ou teste | 1549 | `c3156a8a0a46` |
| [`scripts/README.md`](../../../scripts/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 4353 | `e6fb69ed1138` |
| [`scripts/smoke-test.sh`](../../../scripts/smoke-test.sh) | Script operacional, migração, diagnóstico ou teste | 6285 | `0f9bfdd5bf96` |
| [`scripts/test-admin-console.cjs`](../../../scripts/test-admin-console.cjs) | Script operacional, migração, diagnóstico ou teste | 1539 | `b7c05a12a809` |
| [`scripts/test-cjbank-local.sh`](../../../scripts/test-cjbank-local.sh) | Script operacional, migração, diagnóstico ou teste | 2770 | `8961c3d47251` |
| [`scripts/test-firewall.sh`](../../../scripts/test-firewall.sh) | Script operacional, migração, diagnóstico ou teste | 2712 | `43e2dcebfac7` |
| [`scripts/test-frontend-integration.cjs`](../../../scripts/test-frontend-integration.cjs) | Script operacional, migração, diagnóstico ou teste | 4521 | `5db29d596cf3` |
| [`scripts/test-frontend-motion.cjs`](../../../scripts/test-frontend-motion.cjs) | Script operacional, migração, diagnóstico ou teste | 1421 | `a3debe469e80` |
| [`scripts/test-https.sh`](../../../scripts/test-https.sh) | Script operacional, migração, diagnóstico ou teste | 602 | `4b053139fc59` |
| [`scripts/test-network.sh`](../../../scripts/test-network.sh) | Script operacional, migração, diagnóstico ou teste | 17195 | `d0a758bde61e` |
| [`scripts/trust-dev-ca.sh`](../../../scripts/trust-dev-ca.sh) | Script operacional, migração, diagnóstico ou teste | 4276 | `626d9923b4bb` |
| [`scripts/up-cjbank-local.sh`](../../../scripts/up-cjbank-local.sh) | Script operacional, migração, diagnóstico ou teste | 4305 | `88315883787b` |
| [`scripts/up-https.sh`](../../../scripts/up-https.sh) | Script operacional, migração, diagnóstico ou teste | 3533 | `fc8723d5206f` |
| [`scripts/validate-cjbank-total.sh`](../../../scripts/validate-cjbank-total.sh) | Script operacional, migração, diagnóstico ou teste | 19403 | `be92d4390917` |
| [`scripts/validate-e2e.sh`](../../../scripts/validate-e2e.sh) | Script operacional, migração, diagnóstico ou teste | 22062 | `ff11f366afb5` |
| [`scripts/validate-extreme.sh`](../../../scripts/validate-extreme.sh) | Script operacional, migração, diagnóstico ou teste | 34908 | `bf8127c70f64` |
| [`scripts/validate-grafana-provisioning.py`](../../../scripts/validate-grafana-provisioning.py) | Script operacional, migração, diagnóstico ou teste | 5495 | `97e3dc656a7c` |

## 16 · Manuais, runbooks e playbooks

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`docs/ALLOY_DOCKER_FILES.md`](../../ALLOY_DOCKER_FILES.md) | Documento técnico: ALLOY_DOCKER_FILES | 2141 | `046fabc6365a` |
| [`docs/API_FLUXOS_DADOS_MAIN.md`](../../API_FLUXOS_DADOS_MAIN.md) | Documento técnico: API_FLUXOS_DADOS_MAIN | 21232 | `f9027ceeebc4` |
| [`docs/ARCHITECTURE_CURRENT.md`](../../ARCHITECTURE_CURRENT.md) | Documento técnico: ARCHITECTURE_CURRENT | 9824 | `b92c8a1af7d2` |
| [`docs/architecture.md`](../../architecture.md) | Documento técnico: architecture | 16206 | `b2e06e0658af` |
| [`docs/AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16.md`](../../AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16.md) | Documento técnico: AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16 | 9708 | `c13a79760be7` |
| [`docs/backend-python-migration.md`](../../backend-python-migration.md) | Documento técnico: backend-python-migration | 19488 | `7b16f2dab696` |
| [`docs/CATALOGO_MODULOS_APLICACAO_MAIN.md`](../../CATALOGO_MODULOS_APLICACAO_MAIN.md) | Documento técnico: CATALOGO_MODULOS_APLICACAO_MAIN | 30703 | `93181d413c41` |
| [`docs/CI_TESTES_OPERACAO_MAIN.md`](../../CI_TESTES_OPERACAO_MAIN.md) | Documento técnico: CI_TESTES_OPERACAO_MAIN | 11734 | `757ce2fef533` |
| [`docs/DEPLOYMENT_MODES.md`](../../instalacao/modos-de-deploy.md) | Documento técnico: DEPLOYMENT_MODES | 4595 | `668ae5f6ba2d` |
| [`docs/diagrams/CJ-Bank-Arquitetura-Atual.drawio`](../../diagrams/CJ-Bank-Arquitetura-Atual.drawio) | Diagrama de arquitetura | 260248 | `80eb44adeb57` |
| [`docs/diagrams/CJ-Bank-Arquitetura-Atual.svg`](../../diagrams/CJ-Bank-Arquitetura-Atual.svg) | Diagrama de arquitetura | 30435 | `2b42b7dc61e9` |
| [`docs/diagrams/README.md`](../../diagrams/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 3341 | `b3f1000dd813` |
| [`docs/FRONTEND_REDESIGN_REFERENCES.md`](../../roadmap/redesign-frontend.md) | Documento técnico: FRONTEND_REDESIGN_REFERENCES | 14092 | `e2900a79d1bf` |
| [`docs/HTTPS_LOCAL_CJBANK.md`](../../instalacao/https-local.md) | Documento técnico: HTTPS_LOCAL_CJBANK | 18996 | `5a163bc90693` |
| [`docs/incidente-simulado.md`](../../incidente-simulado.md) | Documento técnico: incidente-simulado | 9613 | `88ff11abeadf` |
| [`docs/INSTALL_HTTPS_NEW_PC.md`](../../instalacao/novo-computador.md) | Documento técnico: INSTALL_HTTPS_NEW_PC | 21159 | `4d34ee643783` |
| [`docs/INSTALLATION_AND_TEST_HISTORY.md`](../validacoes/instalacao-e-testes.md) | Documento técnico: INSTALLATION_AND_TEST_HISTORY | 15313 | `3e289986f3d2` |
| [`docs/INVENTARIO_ARQUIVOS_MAIN.md`](inventario-2026-11-16.md) | Documento técnico: INVENTARIO_ARQUIVOS_MAIN | 69613 | `a4ed957140eb` |
| [`docs/kubernetes-migration.md`](../../kubernetes-migration.md) | Documento técnico: kubernetes-migration | 5294 | `c6be110160fa` |
| [`docs/MANAGER_CONSOLE.md`](../../aplicacao/console-gerencial.md) | Documento técnico: MANAGER_CONSOLE | 4501 | `2aebee8eee2d` |
| [`docs/MAPA_COMPONENTES_CONFIGURACOES_MAIN.md`](../../MAPA_COMPONENTES_CONFIGURACOES_MAIN.md) | Documento técnico: MAPA_COMPONENTES_CONFIGURACOES_MAIN | 30251 | `8351013a3099` |
| [`docs/MOBILE_HTTPS_CA.md`](../../MOBILE_HTTPS_CA.md) | Documento técnico: MOBILE_HTTPS_CA | 6530 | `3454c9f24b1d` |
| [`docs/OBSERVABILIDADE_DETALHADA_MAIN.md`](../../OBSERVABILIDADE_DETALHADA_MAIN.md) | Documento técnico: OBSERVABILIDADE_DETALHADA_MAIN | 14266 | `94efc628a942` |
| [`docs/OBSERVABILITY_CURRENT.md`](../../OBSERVABILITY_CURRENT.md) | Documento técnico: OBSERVABILITY_CURRENT | 6767 | `65fa000272e1` |
| [`docs/OPERATIONS_RUNBOOK.md`](../../OPERATIONS_RUNBOOK.md) | Documento técnico: OPERATIONS_RUNBOOK | 12522 | `3ec57461e57c` |
| [`docs/pix-api.md`](../../pix-api.md) | Documento técnico: pix-api | 2130 | `0c1e6fd900c3` |
| [`docs/playbooks/ALERTA_PROMETHEUS.md`](../../playbooks/ALERTA_PROMETHEUS.md) | Playbook de triagem, evidências, contenção e recuperação | 3030 | `a115069a4986` |
| [`docs/playbooks/AUTENTICACAO_FALHANDO.md`](../../playbooks/AUTENTICACAO_FALHANDO.md) | Playbook de triagem, evidências, contenção e recuperação | 3537 | `d1d1a5e66b34` |
| [`docs/playbooks/FRONTEND_HTTP500.md`](../../playbooks/FRONTEND_HTTP500.md) | Playbook de triagem, evidências, contenção e recuperação | 3447 | `3da5b1c0ace1` |
| [`docs/playbooks/GRAFANA_SEM_DADOS.md`](../../playbooks/GRAFANA_SEM_DADOS.md) | Playbook de triagem, evidências, contenção e recuperação | 3426 | `f1d575a89174` |
| [`docs/playbooks/INCIDENTE_SEGURANCA.md`](../../playbooks/INCIDENTE_SEGURANCA.md) | Playbook de triagem, evidências, contenção e recuperação | 8173 | `e342b45308c5` |
| [`docs/playbooks/LOGS_INDISPONIVEIS.md`](../../playbooks/LOGS_INDISPONIVEIS.md) | Playbook de triagem, evidências, contenção e recuperação | 3022 | `f366cd218125` |
| [`docs/playbooks/MARIADB_INDISPONIVEL.md`](../../playbooks/MARIADB_INDISPONIVEL.md) | Playbook de triagem, evidências, contenção e recuperação | 3425 | `7266088e050b` |
| [`docs/playbooks/MOBILE_HTTPS_NFC.md`](../../playbooks/MOBILE_HTTPS_NFC.md) | Playbook de triagem, evidências, contenção e recuperação | 3004 | `4a0b9c8e54be` |
| [`docs/playbooks/README.md`](../../playbooks/README.md) | Índice de resposta a sintomas/incidentes | 3708 | `3444147909ee` |
| [`docs/playbooks/RECUPERACAO_DADOS.md`](../../playbooks/RECUPERACAO_DADOS.md) | Playbook de triagem, evidências, contenção e recuperação | 2917 | `489e08d6cafa` |
| [`docs/playbooks/TRANSACOES_FALHANDO.md`](../../playbooks/TRANSACOES_FALHANDO.md) | Playbook de triagem, evidências, contenção e recuperação | 3625 | `1288f2ed3fce` |
| [`docs/playbooks/WEB_INDISPONIVEL.md`](../../playbooks/WEB_INDISPONIVEL.md) | Playbook de triagem, evidências, contenção e recuperação | 3578 | `6bf1dd94eeb2` |
| [`docs/playbooks/ZABBIX_BOOTSTRAP.md`](../../playbooks/ZABBIX_BOOTSTRAP.md) | Playbook de triagem, evidências, contenção e recuperação | 2839 | `bde0f578c73f` |
| [`docs/PROJECT_DECISIONS_HISTORY.md`](../../PROJECT_DECISIONS_HISTORY.md) | Documento técnico: PROJECT_DECISIONS_HISTORY | 6397 | `f71a37da52f3` |
| [`docs/README.md`](../../README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 12386 | `c314cb2c7744` |
| [`docs/runbooks/ACESSOS_E_SEGREDOS.md`](../../runbooks/ACESSOS_E_SEGREDOS.md) | Runbook de operação segura, pré-checagem, comandos e critérios | 3336 | `ad766986dc84` |
| [`docs/runbooks/BACKUP_RESTAURACAO.md`](../../runbooks/BACKUP_RESTAURACAO.md) | Runbook de operação segura, pré-checagem, comandos e critérios | 3912 | `aeb031f92381` |
| [`docs/runbooks/DEPLOY_ATUALIZACAO.md`](../../runbooks/DEPLOY_ATUALIZACAO.md) | Runbook de operação segura, pré-checagem, comandos e critérios | 3352 | `8c93e0da04bd` |
| [`docs/runbooks/MANUTENCAO_VERSOES.md`](../../runbooks/MANUTENCAO_VERSOES.md) | Runbook de operação segura, pré-checagem, comandos e critérios | 2627 | `0e99a1a5878d` |
| [`docs/runbooks/MOBILE_NFC.md`](../../runbooks/MOBILE_NFC.md) | Runbook de operação segura, pré-checagem, comandos e critérios | 2754 | `372bcc35c8a3` |
| [`docs/runbooks/OBSERVABILIDADE.md`](../../runbooks/OBSERVABILIDADE.md) | Runbook de operação segura, pré-checagem, comandos e critérios | 3540 | `4256c2669d4b` |
| [`docs/runbooks/OPERACAO_DIARIA.md`](../../runbooks/OPERACAO_DIARIA.md) | Runbook de operação segura, pré-checagem, comandos e critérios | 3240 | `c47647f7f297` |
| [`docs/runbooks/README.md`](../../runbooks/README.md) | Índice de procedimentos operacionais | 3387 | `f3b6c1e87d54` |
| [`docs/runbooks/REDE_HTTPS.md`](../../runbooks/REDE_HTTPS.md) | Runbook de operação segura, pré-checagem, comandos e critérios | 2863 | `1ee3e77839e7` |
| [`docs/runbooks/VALIDACAO_TESTES.md`](../../runbooks/VALIDACAO_TESTES.md) | Runbook de operação segura, pré-checagem, comandos e critérios | 3249 | `3ccc0234788f` |
| [`docs/runbooks/ZABBIX_PROVISIONAMENTO.md`](../../runbooks/ZABBIX_PROVISIONAMENTO.md) | Runbook de operação segura, pré-checagem, comandos e critérios | 2934 | `58cb2b0cbe76` |
| [`docs/SECURITY_BOUNDARIES.md`](../../SECURITY_BOUNDARIES.md) | Documento técnico: SECURITY_BOUNDARIES | 7032 | `e6cf5796474d` |
| [`docs/SERVICES_AND_CONTRACTS.md`](../../SERVICES_AND_CONTRACTS.md) | Documento técnico: SERVICES_AND_CONTRACTS | 7865 | `618dc72b26b2` |
| [`docs/VALIDATION_MATRIX.md`](../../VALIDATION_MATRIX.md) | Documento técnico: VALIDATION_MATRIX | 8497 | `61b067b2b951` |
| [`docs/validation-2026-10-29.md`](../../validation-2026-10-29.md) | Documento técnico: validation-2026-10-29 | 6634 | `505a923cdf5a` |
| [`docs/VERSOES_DEPENDENCIAS_MAIN.md`](../../VERSOES_DEPENDENCIAS_MAIN.md) | Documento técnico: VERSOES_DEPENDENCIAS_MAIN | 41415 | `8fc5166f60e8` |

| [`docs/runbooks/VALIDACAO_PONTA_A_PONTA.md`](../../runbooks/VALIDACAO_PONTA_A_PONTA.md) | Runbook de testes ponta a ponta e idempotência | 9458 | `615a2c56c27b` |
## 17 · Raiz e segurança

| Arquivo | Papel declarado no projeto | Bytes | Blob SHA (12) |
| --- | --- | ---: | --- |
| [`.gitignore`](../../../.gitignore) | Regras Git de arquivos locais/segredos | 471 | `cec687ad5cb4` |
| [`apps/README.md`](../../../apps/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 2527 | `fd7855dcb0aa` |
| [`assets/cj-bank-banner.jpg`](../../../assets/cj-bank-banner.jpg) | Artefato versionado: conferir uso nos arquivos e guias relacionados | 4198 | `b38c6d0b990e` |
| [`evidence/.gitkeep`](../../../evidence/.gitkeep) | Artefato versionado: conferir uso nos arquivos e guias relacionados | 0 | `e69de29bb2d1` |
| [`README.md`](../../../README.md) | Página principal do repositório | 60399 | `2c35e483a688` |
| [`security/README.md`](../../../security/README.md) | Guia local de arquitetura, versões, operação, configuração e limitações | 9178 | `4e4f2a64bdce` |

| [`assets/README.md`](../../../assets/README.md) | Documentação dos recursos de apresentação | 934 | `b5a9bd7d782b` |
| [`evidence/README.md`](../../../evidence/README.md) | Guia de evidências de execução sem segredos | 2086 | `21916a4b4157` |
## Como manter este documento

1. Capture novamente a árvore com `git ls-tree -r -l HEAD` ou Git Trees API e compare caminhos, tamanhos e SHA dos arquivos.
2. Atualize o mapa de serviços, versões e contratos sempre que mudar código, Compose, lockfiles, manifests ou regras.
3. Registre o commit/ambiente e execute testes do componente antes de afirmar que uma integração funciona.
4. Nunca inclua tokens, senhas, dumps SQL ou chaves privadas nos documentos.
