# Playbook — Alerta Prometheus ou falha de entrega do Alertmanager

> **Gatilho:** observar o sintoma descrito no título. **Impacto potencial:** Impacto depende da regra; crítico se indisponibilidade de serviço, atenção para falsos positivos de testes sintéticos. Não alterar produção ou dados de terceiros; este é um laboratório em Docker Compose.

## 1. Triagem factual e acionamento

Registrar horário, SHA `main`, projeto Compose, serviços atingidos e erro exato, sem expor credenciais. Separar fatos do que ainda é hipótese.

## 2. Hipóteses a testar

- Regra com valor verdadeiro sustentado `for` na janela relevante
- Prometheus target sem scrape ou série inexistente
- Rate de login/transferência gerado artificialmente pelo `load-generator`
- Alertmanager sem token MITRE/receptor opcional, arquivo de configuração inválido
- Receiver default-log não envia e-mail/Discord por configuração

## 3. Coleta de evidências (somente leitura)

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps prometheus alertmanager load-generator
dc logs --tail=90 prometheus alertmanager
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/rules
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/alerts
curl --noproxy '*' -fsS http://127.0.0.1:9093/api/v2/alerts
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/targets
```

Antes de ações corretivas, preservar logs e registrar se o problema continua reproduzível. Não compartilhar dumps brutos de credenciais, sessões ou transações.

## 4. Contenção proporcional

Classificar cada `alertname`, labels `job/servico/severity` e causa antes de suprimir ou editar limiar. Se há aumento legítimo de erros, priorizar serviço afetado. Não alterar roteamento para webhook público sem autenticação.

## 5. Recuperação controlada

Restabelecer scrape, serviço alvo ou regras com correção validada. Se falha só na entrega MITRE, recordar que `mitre-receiver` é opcional e requer rede/token; preservar alerta original no Prometheus/Alertmanager, corrigir configuração de forma controlada.

## 6. Critérios de retorno

`/api/v1/rules` contém sete regras e seus status; alertas que deveriam disparar atingem Alertmanager; recuperação observada e entrega externa (se configurada) comprovada por logs.

## 7. Comunicação e encerramento

Informar impacto, hipótese confirmada/descartada, ação aplicada, resultado de testes, tempo de indisponibilidade e pendências; atualizar runbook e registrar regressão. Em suspeita de comprometimento, seguir [INCIDENTE_SEGURANCA.md](INCIDENTE_SEGURANCA.md) antes de apagar ou sobrescrever evidências.

**Referências:** [Prometheus](../../monitoring/prometheus/README.md), [Alertmanager](../../monitoring/alertmanager/README.md), [MITRE](../../monitoring/mitre/README.md).