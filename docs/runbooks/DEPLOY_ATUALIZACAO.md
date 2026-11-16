# Runbook — atualizar `main`, reconstruir e fazer rollback do CJ-PROJECT

**Aplicação:** projeto Linux com `infra/.env` e volumes existentes. **Responsável:** mantenedor com acesso Git/Docker. **Pré-condições:** status Git limpo ou mudanças locais preservadas, backup válido antes de mudança de esquema/credenciais.

## 1. Classificar o impacto antes de aplicar

| Arquivos alterados | Conduta |
| --- | --- |
| Somente `apps/frontend/public/**` e CSS/JS | `up -d --build --no-deps frontend` |
| `apps/frontend/Dockerfile` ou package lock | Rebuild do frontend + teste health e página / |
| `apps/backend/**` | Rebuild serviços impactados; atenção à biblioteca `common` usada pelos três |
| `db/mariadb/*.sql` | **Backup e plano de migração**; init scripts não rodam em volume existente |
| `infra/docker-compose*.yml` | `dc config --quiet`, revisar portas, redes e volumes antes de `up` |
| `apps/*/nginx.conf`, CA/TLS | `nginx -t`, testes de certificado e de rotas |
| `monitoring/**`, `logging/**` | Testar datasources, logs e séries, não apenas health |

## 2. Conferência e atualização Git

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || { echo "ERRO: configure infra/.env"; exit 1; }
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
git branch --show-current
git status -sb
git log -1 --oneline
# Se houver alteração local, investigar antes do pull; nunca usar reset --hard.
git pull --ff-only origin main || exit 1
git log -1 --oneline
dc config --quiet
```

## 3. Aplicar só frontend (mudança visual)

```bash
dc up -d --build --no-deps frontend
curl --noproxy '*' -fsS -o /dev/null -w '%{http_code}\n' https://cjbank.com/
dc logs --tail=60 frontend
```

Por exemplo, o incidente de `EACCES /app/public/index.html` foi corrigido no Dockerfile com `RUN chmod -R a+rX /app/public` antes de `USER node`; alterações de Dockerfile exigem rebuild e criação de novo container. Recarregar Firefox com Ctrl+Shift+R.

## 4. Aplicar mudança geral (com janela de manutenção)

```bash
# Script instala/renova TLS, mantém .env/volumes e executa Compose HTTPS
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh
dc ps
```

**Atenção:** script de inicialização não substitui migração SQL. Não altere JWT/MFA/credenciais existentes durante deploy, a menos que haja plano de rotação.

## 5. Rollback controlado

1. Registre SHA anterior e atual, erro e logs, e preserve segredos/volumes.
2. Se foi apenas frontend, refaça build do **código aprovado anteriormente** em uma cópia/checkout seguro, sem `reset --hard` e sem perder alterações locais.
3. Se alterou esquema, **rollback de código pode ser incompatível com a base já migrada**. Precisa de backup e procedimento de banco, nunca `down -v`.
4. Revalide TLS, landing, APIs, dashboards e séries após a reversão.

## 6. Critérios de aprovação

`dc config --quiet`; serviços esperados healthy; landing e APIs 200; endpoints de negócio autorizados com conta fictícia; Zabbix bootstrap sem erro, Grafana datasources e Loki recebendo dados recentes. Registrar PASS/FAIL/WARN/SKIP do [validador](VALIDACAO_TESTES.md). Ver [falha web](../playbooks/WEB_INDISPONIVEL.md).
