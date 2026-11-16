# Playbook — Logs ausentes na cadeia Alloy → Loki → Grafana

> **Gatilho:** observar o sintoma descrito no título. **Impacto potencial:** Perda de rastreabilidade, diagnóstico e evidências. Pode ser alto se houver outro incidente em curso. Não alterar produção ou dados de terceiros; este é um laboratório em Docker Compose.

## 1. Triagem factual e acionamento

Registrar horário, SHA `main`, projeto Compose, serviços atingidos e erro exato, sem expor credenciais. Separar fatos do que ainda é hipótese.

## 2. Hipóteses a testar

- Caminho `DOCKER_CONTAINER_LOGS_DIR` divergente do host/driver diferente de `json-file`
- Alloy sem permissão de leitura ou `alloy_data` inacessível
- Labels `com.docker.compose.project` não chegam a `attrs` e filtro descarta os eventos
- Loki sem espaço/indisponível; datasource Grafana apontando para URL errada
- Janela de consulta além da retenção de `168h`

## 3. Coleta de evidências (somente leitura)

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps alloy loki grafana
dc logs --tail=120 alloy loki
curl --noproxy '*' -fsS http://127.0.0.1:3100/ready
curl --noproxy '*' -fsSG \
 --data-urlencode 'query={compose_project=~".+"}' \
 --data-urlencode 'limit=10' \
 http://127.0.0.1:3100/loki/api/v1/query_range
grep -nE 'source.file|stage.docker|stage.labels|compose_project|loki.write' logging/alloy/config.alloy
```

Antes de ações corretivas, preservar logs e registrar se o problema continua reproduzível. Não compartilhar dumps brutos de credenciais, sessões ou transações.

## 4. Contenção proporcional

Preservar JSON logs/volumes atuais e timestamps. Não executar `prune`, truncar logs ou deletar `loki_data`; se armazenamento crítico, obter autorização e backup antes de qualquer retenção extraordinária.

## 5. Recuperação controlada

Corrigir exatamente o elemento diagnosticado: permissão/mount Alloy, driver JSON/labels Compose, conectividade `loki:3100` ou datasource `Loki`. Reiniciar somente serviço afetado e verificar fluxo de ponta a ponta; não desativar filtro de escopo sem decisão de privacidade.

## 6. Critérios de retorno

Eventos novos com labels `compose_project` e `container` consultáveis no Loki e Grafana Explore; latência aceitável; fonte e período claramente indicados.

## 7. Comunicação e encerramento

Informar impacto, hipótese confirmada/descartada, ação aplicada, resultado de testes, tempo de indisponibilidade e pendências; atualizar runbook e registrar regressão. Em suspeita de comprometimento, seguir [INCIDENTE_SEGURANCA.md](INCIDENTE_SEGURANCA.md) antes de apagar ou sobrescrever evidências.

**Referências:** [Alloy](../../logging/alloy/README.md), [Loki](../../logging/loki/README.md), [runbook observabilidade](../runbooks/OBSERVABILIDADE.md).