# CJ-PROJECT — CI/CD, testes, validação e operações da main

> Auditoria de arquivos versionados em 16/11/2026; **não é log de execução**, nem confirma que o GitHub Actions está verde no commit. Procedimentos de escrita e alterações no banco devem ocorrer somente no laboratório. Não publique saída com segredos.

## 1. Jobs reais declarados no GitHub Actions

Arquivo fonte: [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml). Eventos: push, pull_request e execução manual; runner declarado `ubuntu-24.04`; permissões do workflow incluem `contents: read`.

| Job | Função e validação |
| --- | --- |
| `test` | Validação principal, backend Python em MariaDB efêmero, contratos de frontend/mobile, rede, Compose, segurança e métricas |
| `mobile-https-contracts` | Contrato de HTTPS mobile e configuração Compose segura |
| `grafana-dashboard-import` | Importação/validação dos dashboards Grafana no ambiente CI |
| `backend-images` | Build independente das três imagens FastAPI |
| `dependency-security` | Auditoria de dependências e segredos/pins |

### Etapas de pipeline (nomes extraídos do arquivo)

**test**

- Validate Compose configuration
- Validate Nginx firewall and gateway configurations
- Validate Grafana provisioning and dashboard JSON
- Validate Grafana Alloy log pipeline
- Test Python backend with temporary MariaDB
- Check JavaScript and shell syntax
- Validate and audit Node service dependencies
- Test mobile amount and NFC logic
- Verify accessible motion contract
- Verify preserved frontend and backend contracts
- Build reproducible Expo mobile image
- Test vendored deepmerge security regressions
- Report mobile dependency audit
- Bundle Expo Android app
- Bundle Expo Web app
- Check Python static correctness
- Parse YAML configuration and Kubernetes manifests
- Smoke-test firewall, internal networks and API Gateway routes
- Clean up application stack
- Clean up test containers

**mobile-https-contracts**

- Test NFC, HTTPS URL and Android trust configuration
- Issue throwaway CA and validate TLS edge Nginx
- Validate HTTPS-only Compose overlay

**grafana-dashboard-import**

- Validate dashboard files and datasource mappings
- Start Grafana 13 using the real provisioning files
- Prove all three dashboards load through Grafana API
- Clean up isolated Grafana

**backend-images**

- Build auth-service image
- Build accounts-api image
- Build payments-service image

**dependency-security**

- Install pinned audit tool
- Audit all backend runtime and test requirements
- Enforce MariaDB transactional database boundary

### Versões declaradas de ferramentas de qualidade

- Python do runner: `3.12` em jobs que usam setup-python; imagens de backend/testes: `python:3.12-slim`.
- Ruff: `0.17.3`; pytest: `9.2.0`; mypy: `1.14.0` nos `requirements-dev.txt`. Configuração da qualidade: `apps/backend/pyproject.toml` (Ruff `py312`, line-length `120`, regras E/F/I/UP/B/ASYNC/S/SIM/RUF; mypy Python 3.12).
- `npm ci` usa os lockfiles do projeto; imagens Node são declaradas no [catálogo de versões](../referencia/versoes-e-dependencias.md).
- Dependabot: atualizações semanais pip, npm-mobile e Actions; `.github/dependabot.yml`.
- CI **não faz deploy automático** em produção. Os `down -v` presentes no CI referem-se a containers/volumes efêmeros do runner — jamais reutilizar esses comandos na instância real.

## 2. Matriz dos scripts de verificação e operação

| Arquivo | Escopo / efeito | Quando executar |
| --- | --- | --- |
| [`scripts/up-cjbank-local.sh`](../../scripts/up-cjbank-local.sh) | Configura DNS local, CA/certificado e sobe stack HTTPS com hardening | Instalação Debian/Kali local; altera host |
| [`scripts/up-https.sh`](../../scripts/up-https.sh) | Sobe Compose base + overlays HTTPS/security e valida TLS | Após preparar .env e CA |
| [`scripts/dev-ca.sh`](../../scripts/dev-ca.sh) | Gera CA privada/leaf 60 dias com SAN | Instalação/renovação, proteger ca.key |
| [`scripts/trust-dev-ca.sh`](../../scripts/trust-dev-ca.sh) | Confia na CA pública local em Debian e Firefox/NSS | Host de laboratório, não divulgar chave privada |
| [`scripts/test-cjbank-local.sh`](../../scripts/test-cjbank-local.sh) | Testa resolução 127.0.0.1, cadeia+SAN, 443, HTML e healths sem -k | Após HTTPS; leitura apenas |
| [`scripts/test-https.sh`](../../scripts/test-https.sh) | Testa TLS com CA explícita, porta 8443 padrão | Modo legado HTTPS |
| [`scripts/validate-cjbank-total.sh`](../../scripts/validate-cjbank-total.sh) | Auditoria 12 seções da stack HTTPS, serviços, HTTPS, bancos, Zabbix, Grafana; CJ_DEEP=1 teste extra isolado | Instância local; verifique comandos e privilégios |
| [`scripts/validate-extreme.sh`](../../scripts/validate-extreme.sh) | Auditoria abrangente de Git, segredos, Compose, redes, bancos, segurança, observabilidade e testes | Diagnóstico geral; não reinicia stack |
| [`scripts/validate-e2e.sh`](../../scripts/validate-e2e.sh) | Usa **Compose base da stack ativa**: cria usuário/conta, Pix, tenta pagamento, valida DB e executa cleanup SQL | Exige stack completa segregada; `docker-compose.test.yml` isolado não basta |
| [`scripts/smoke-test.sh`](../../scripts/smoke-test.sh) | Cadastro, transferência a partir do seed `cliente1`, pagamento e métricas | **Modifica saldo/ledger seed e não limpa resultados: só em stack isolada descartável** |
| [`scripts/test-network.sh`](../../scripts/test-network.sh) | Testa redes Docker, DNS, isolamento, targets e Alloy→Loki | Com stack no ar; cria probes temporários |
| [`scripts/test-firewall.sh`](../../scripts/test-firewall.sh) | Métodos, CORS, negação de métricas e arquivos, autenticação | Com borda acessível |
| [`scripts/test-frontend-integration.cjs`](../../scripts/test-frontend-integration.cjs) | Verifica contratos de integração web em Node | Qualidade frontend |
| [`scripts/test-frontend-motion.cjs`](../../scripts/test-frontend-motion.cjs) | Valida o sistema progressivo de animação web | Alterações de UI |
| [`scripts/test-admin-console.cjs`](../../scripts/test-admin-console.cjs) | Validação do console gerencial | Alterações em RBAC/admin |
| [`scripts/check-grafana-dashboards.py`](../../scripts/check-grafana-dashboards.py) | Consulta HTTP API Grafana para dashboards provisionados | Após startup Grafana; credencial via env |
| [`scripts/validate-grafana-provisioning.py`](../../scripts/validate-grafana-provisioning.py) | Audita arquivos de provisioning Grafana | CI e mudanças em dashboards |
| [`scripts/admin-grant-role.sh`](../../scripts/admin-grant-role.sh) | Concede role gerencial, requer privilégios e auditoria | Somente operador autorizado |
| [`scripts/admin-revoke-role.sh`](../../scripts/admin-revoke-role.sh) | Revoga role gerencial, requer privilégios | Somente operador autorizado |
| [`scripts/migrate-db.sh`](../../scripts/migrate-db.sh) | Migração controlada de esquema persistente | Após backup, revisar SQL |
| [`scripts/migrate-admin.sh`](../../scripts/migrate-admin.sh) | Migração gerencial (tabelas roles/admin) | Após backup, revisar SQL |
| [`scripts/golden/generate_golden_vectors.js`](../../scripts/golden/generate_golden_vectors.js) | Gera vetores goldens para regressão | Manutenção de testes backend |

## 3. Validador HTTPS total: doze domínios de controle

- **01/12:** Repositorio, integridade e segredos.
- **02/12:** Codigo, front, testes, sintaxe e acessibilidade.
- **03/12:** Docker Compose e hardening do HTTPS.
- **04/12:** Containers, replicas, saude e persistencia.
- **05/12:** DNS, CA, certificado, SAN e HTTPS.
- **06/12:** Todas as paginas e recursos web essenciais.
- **07/12:** APIs, autorizacao, borda e exposicao indevida.
- **08/12:** Banco transacional e PostgreSQL Zabbix: consultas read-only.
- **09/12:** Observabilidade: 8 servicos HTTP.
- **10/12:** Grafana: datasources provisionados.
- **11/12:** Zabbix: API, monitoramento do MariaDB.
- **12/12:** Recursos do host e testes backend opcionais.

O relatório distingue `PASS/FAIL/WARN/SKIP`; `CJ_DEEP=1` adiciona backend/testes em ambiente temporário. Testes HTTP 200 não substituem login real no Firefox; verifique dashboards e séries Prometheus por métricas reais. `SKIP` e `WARN` devem constar no relatório final e não ser somados como sucesso.

## 4. Testes de backend, frontend, mobile e banco

| Área | Arquivos | Requisito ou efeito |
| --- | --- | --- |
| Backend comum | `apps/backend/common/tests/` | ASGI, segurança, logs, config e utilitários |
| Auth | `apps/backend/auth-service/tests/unit`, `tests/integration` | JWT, sessão, bcrypt, OAuth, contrato SQL |
| Accounts | `apps/backend/accounts-api/tests/unit`, `tests/integration` | transferências, Pix, cartões, MFA, admin, checks, idempotência |
| Payments | `apps/backend/payments-service/tests/unit`, `tests/integration` | negócio, HTTP e contrato com Accounts |
| Goldens | `apps/backend/*/tests/unit/golden` | vetores/versionamento regressão; podem ser volumosos |
| Frontend | `scripts/test-frontend-integration.cjs`, `scripts/test-frontend-motion.cjs`, `scripts/test-admin-console.cjs` | JS/UI, integração, acessibilidade/motion |
| Mobile | `apps/mobile/test/*.test.cjs`, `apps/mobile/vendor/deepmerge/test` | lógica bancária, HTTPS contract e segurança da lib vendor |
| SQL isolado | `infra/docker-compose.test.yml` + `apps/backend/Dockerfile.test` | MariaDB em tmpfs, testes geram dados e descartam ambiente efêmero |

**Não confundir** os testes SQL isolados com transações reais, replicação MariaDB ou recuperação de desastre. A branch atual contém smoke, E2E e suites, mas o sucesso de cada teste deve ser comprovado por logs recentes do ambiente específico.

## 5. Procedimento de execução sem destruir dados

### Testes somente de leitura (após HTTPS configurado)

```bash
cd ~/Projects/CJ-PROJECT
git status -sb
bash scripts/test-cjbank-local.sh
bash scripts/validate-cjbank-total.sh
```

### Validação de configuração (não divulga env interpolado)

```bash
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml config --quiet
```

### Teste de backend **isolado** (pode criar/remover volumes apenas do projeto de testes)

```bash
sudo docker compose -f infra/docker-compose.test.yml up \
  --build --abort-on-container-exit --exit-code-from backend-tests
# A limpeza do ambiente efêmero deve ter alvo explícito; nunca usar down -v da stack principal.
```

### Ativar teste profundo (somente após revisar seus efeitos)

```bash
CJ_DEEP=1 bash scripts/validate-cjbank-total.sh
```

## 6. Critérios de evidência, logs e limitações

- Para relatório técnico registre commit SHA, imagem/digest, modo de Compose, perfis, resultado PASS/FAIL/WARN/SKIP, versões Docker/Compose/Node/Python, horário e saída anonimizada; nunca publique env, tokens, usuários de verdade ou dumps SQL.
- As instâncias grafana/zabbix/prometheus podem estar `Running` sem coleta válida; verifique data sources e targets, por exemplo `http://127.0.0.1:9090/targets` (acesso local).
- O projeto não comprova por arquivo: navegador Firefox interativo, OAuth Google, NFC mobile nativo, recuperação DR, redundância do MariaDB, MITRE webhook ativo, produção, tolerância a falha de região ou segurança bancária certificada.
- O `scripts/validate-e2e.sh` foi concebido originalmente para a borda HTTP; no modo TLS revise `BASE_URL`, CA do host e impactos de escrita/limpeza antes de usar.
- Não executar comandos perigosos de limpeza (`docker compose down -v`, `docker system prune --volumes`) contra dados persistentes.

Referências: [Mapa de componentes](../referencia/catalogo-de-configuracoes.md), [API e SQL](../referencia/catalogo-de-apis.md), [Versões](../referencia/versoes-e-dependencias.md), [Validação existente](matriz-de-validacao.md).
