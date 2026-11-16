# Playbook — Grafana inicia mas não mostra métricas, logs ou dashboards

> **Gatilho:** Dashboards vazios, `No data`, datasource indisponível ou Grafana não consegue iniciar. **Severidade inicial sugerida:** Média; alta quando perda de visibilidade durante outro incidente. Ajuste conforme impacto real; não presumir causa só pelo sintoma. **Ambiente:** laboratório da `main` com HTTPS/Compose e operações fictícias.

## 1. Triagem e impacto

- Confirmar momento de início, SHA Git, serviços afetados, alcance (web, API, DB, monitoramento) e quem observou o problema.
- Separar **fatos**, **hipóteses** e **ação proposta**. Registrar resposta HTTP e erros concretos sem segredos.
- Não usar `docker compose down -v`, recriar banco ou regenerar senhas enquanto causa não estiver confirmada.

## 2. Hipóteses que precisam de teste

1. Prometheus target `up=0` ou intervalo sem eventos
2. Alloy não está ingerindo logs para Loki
3. Zabbix bootstrap com exit não zero bloqueia Grafana
4. JSON dashboards Grafana v2 não importado pelo file provisioning clássico
5. Plugin Zabbix/credenciais API incompatíveis

## 3. Coleta de evidências — somente leitura

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps grafana prometheus loki alloy zabbix-bootstrap zabbix-web
dc logs --tail=110 grafana zabbix-bootstrap
curl --noproxy '*' -fsS http://127.0.0.1:3001/api/health
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/targets
curl --noproxy '*' -fsS http://127.0.0.1:3100/ready
python3 scripts/validate-grafana-provisioning.py
```

Guarde logs/observações com data, commit e contexto mínimo; o resultado do comando pode conter informação interna. **Não envie tokens, CPF, senha ou dump de transações.**

## 4. Contenção e decisões

- Classificar por datasource: Prometheus, Loki ou Zabbix; não reconstruir todos os containers sem evidência.
- Conferir se os três JSONs existem e o provider monta o diretório `provisioning/dashboards/json`.
- Confirmar importação dos dois dashboards `dashboard.grafana.app/v2` versus um legado; arquivos podem existir sem aparecer na UI.
- Checar `grafana_reader` e `ZABBIX_GRAFANA_PASSWORD` na origem, sem imprimir o segredo.

## 5. Recuperação proporcional à causa

Corrigir a fonte que falhou, testar consulta nativa e só então retestar Grafana e seus 27 painéis declarados. Se Zabbix bootstrap falhou, usar playbook próprio em vez de reset de volume.

## 6. Validação de retorno

`api/health` OK, três datasources respondendo, pasta Banco Aurora com painéis carregados, queries reais no período, dados recentes e origem identificada.

## 7. Encerramento e pós-incidente

Registrar impacto observado, causa demonstrada versus hipótese não confirmada, comando de correção, versões, status de serviços, teste de regressão, falhas residuais, rollback disponível e melhoria preventiva. Se relacionado a acesso indevido ou dado sensível, abrir [playbook de incidente de segurança](INCIDENTE_SEGURANCA.md) e preservar evidências antes de mudanças.

**Referências:** [Grafana](../../monitoring/grafana/README.md), [runbook observabilidade](../runbooks/OBSERVABILIDADE.md), [Zabbix](ZABBIX_BOOTSTRAP.md).