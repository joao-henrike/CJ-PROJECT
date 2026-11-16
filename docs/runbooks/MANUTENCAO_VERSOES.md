# Runbook — controle de versões, dependências e documentação

**Objetivo:** manter declarações de versão corretas e rastreáveis após cada atualização da `main`. A tag Docker ou o range npm **não prova** a versão executada no host.

## Fontes de verdade

| Tecnologia | Fonte principal | Exemplo |
| --- | --- | --- |
| Docker | `infra/docker-compose*.yml` e `*/Dockerfile` | Loki `3.7.8`, Nginx `1.30.6-alpine3.24-slim` |
| Python | `apps/backend/*/requirements.txt` | FastAPI `0.162.0` |
| Node/npm | `package.json` e `package-lock.json` | Frontend Express `^4.22.3` / versão resolvida no lock |
| Mobile | `apps/mobile/package.json` e `app.json` | Expo `~58.0.21` |
| CI | `.github/workflows/ci.yml` | Runner, Actions e checks |
| MITRE | `monitoring/mitre/data/version.txt` | Enterprise ATT&CK `19.2` |

## Auditoria por alteração

1. Anotar commit anterior/novo, diff e quais diretórios/containers foram impactados.
2. Atualizar `docs/VERSOES_DEPENDENCIAS_MAIN.md`, `docs/MAPA_COMPONENTES_CONFIGURACOES_MAIN.md` e README do componente.
3. Confirmar que instalação nova reproduz o código: `npm ci` em projetos Node; Python pinado por requirements; notar transitive deps não hash-pinned; digest Docker opcional para rigor adicional.
4. Executar testes/lint/CI pertinentes, reconstruir imagens afetadas, monitorar logs/health e registrar evidência.
5. Verificar vulnerabilidades e mudanças de compatibilidade em **fontes oficiais** no momento da atualização; não atualizar todos os pacotes cegamente.
6. Se `db/mariadb/` ou APIs mudarem, planejar migrações e rollback compatíveis com volumes persistentes.

## Comandos de inspeção sem segredos

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
git diff --stat HEAD~1 HEAD
git diff --name-only HEAD~1 HEAD
dc config --images
dc ps
```

Evite publicar `docker compose config` completo, que pode interpolar senhas. Após build, inspecionar digests locais e versões dentro de containers sem copiar variáveis. Para cada nova mudança documental, atualizar índices `docs/README.md`, `apps/README.md`, `monitoring/README.md`, `logging/README.md`.

**Critérios de pronto:** versões e configurações declaradas identificadas, teste e rollback documentados, nenhuma senha versionada, links operacionais íntegros. Veja [inventário](../INVENTARIO_ARQUIVOS_MAIN.md) e [auditoria](../AUDITORIA_DOCUMENTACAO_MAIN_2026-11-16.md).
