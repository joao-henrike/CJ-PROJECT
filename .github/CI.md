# GitHub — CI, qualidade e atualização das dependências

[Voltar à página principal](../README.md) · [Central de documentação](../README.md#central-de-documentação)

> Fonte: [workflow CI](workflows/ci.yml), [Dependabot](dependabot.yml). Esta pasta contém **automação declarada no GitHub**; a existência de workflows **não prova que uma execução recente passou**. Os resultados devem ser conferidos por commit SHA na aba Actions.

## CI na main

| Configuração | Valor/fonte |
| --- | --- |
| Workflow | `CI`, em `workflows/ci.yml` |
| Gatilhos | `push` em `main`, `TESTE`, `TESTE2`, `feature/mariadb-migration`; PR para `main`/`TESTE2`; `workflow_dispatch` |
| Permissões | `contents: read` |
| Runner | `ubuntu-24.04` |
| Concorrência | Agrupamento por workflow/ref, cancelamento para PRs |
| Action checkout | `actions/checkout@v7`, `persist-credentials: false` |
| Setup Python | `actions/setup-python@v7` |
| Jobs | `test`, `mobile-https-contracts`, `grafana-dashboard-import`, `backend-images`, `dependency-security` |

### O que cada grupo valida

- **Compose e TLS/rede:** `docker compose config --quiet`, sintaxe Nginx `nginx -t`, políticas de IP/headers da borda e validação do pipeline Alloy.
- **Backend e MariaDB:** testes Python em Compose efêmero (`infra/docker-compose.test.yml`), build das APIs e checks de qualidade; não usa o volume transacional do host.
- **Node/Frontend:** sintaxe JS, locks npm e `npm audit`, motion/acessibilidade, integração de frontend e assets.
- **Mobile:** testes de lógica NFC e valores, `expo`/deepmerge e auditoria de dependências.
- **Grafana:** sintaxe/provisioning JSON e teste específico de importação; validar separadamente os dashboards no Grafana instalado.
- **Supply chain:** `dependency-security` inspeciona dependências; não equivale à garantia de ausência de vulnerabilidades.

## Dependabot

Arquivo [`dependabot.yml`](dependabot.yml) configura verificações **semanais**, limite de **5 PRs** por ecossistema/caminho. Ele cobre npm `apps/mobile`; pip `apps/backend` e os três serviços; GitHub Actions na raiz. **Frontend/portal/autoscaler/load-generator npm não estão listados separadamente no Dependabot**, logo não presumir atualização automática de seus pacotes.

## Fluxo de contribuição

1. Alterar código/config com escopo claro e registrar SHA/branch.
2. Atualizar o README do componente, [catálogo de versões](../docs/referencia/versoes-e-dependencias.md) e [runbook de versões](../docs/runbooks/MANUTENCAO_VERSOES.md).
3. Executar testes locais relevantes (especialmente sem dados reais e sem destruir volumes).
4. Abrir PR, conferir workflow real e analisar alertas/dependências; não interpretar `SKIP` como `PASS`.
5. Se alterar schema MariaDB, preparar backup e migração; se modificar Docker Compose, comprovar `config --quiet` de HTTPS e overlays.

## Verificação

Na UI do GitHub: abra **Actions → CI → workflow run por commit SHA**, confira cada job e artefato; em Dependabot, examine PRs antes de aceitar mudanças de major. Na CLI local, `git rev-parse HEAD` e `git status -sb` localizam a revisão, mas **não consultam o status remoto**.

Referências: [CI detalhada](../docs/qualidade/ci-cd.md), [testes](../docs/runbooks/VALIDACAO_TESTES.md), [runbooks](../docs/runbooks/README.md).
