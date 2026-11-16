# Load Generator — tráfego sintético de operações bancárias

> Base `node:24.22.2-alpine3.24` (Dockerfile), código em [index.js](index.js), `package.json` sem dependências npm externas de runtime. **Não é ferramenta de benchmark ou prova de escalabilidade.**

## Papel e aplicação

O serviço `load-generator` é **iniciado pelo Compose base** (não exige profile) e conversa **apenas com o firewall** pela `client_net`, usando `GATEWAY_URL=http://firewall` e `REQUEST_INTERVAL_MS=1000` no Compose.

Ciclo: escolhe um dos usuários de seed `cliente1` a `cliente5`, faz POST `/api/auth/login`, depois escolhe uma ação. Valores no código: cerca de **10%** de logins deliberadamente inválidos; entre logins aceitos, ~70% transferências, ~20% pagamentos e ~10% consulta de saldo. Em transferências, cerca de **15%** usam valor alto para simular insuficiência de saldo. Esses percentuais são probabilidades por ciclo, não taxas reais garantidas.

- Tokens JWT são tratados no processo; não devem aparecer em logs.
- Transferências e pagamentos **escrevem no ledger fictício**; o gerador não é somente leitura.
- Gera métricas de login/transferência/pagamentos via APIs e logs Docker→Alloy→Loki.
- Não utiliza dinheiro real nem serviços financeiros externos.

## Configurações e riscos

| Variável | Compose base | Significado |
| --- | --- | --- |
| `GATEWAY_URL` | `http://firewall` | Endereço DNS interno |
| `REQUEST_INTERVAL_MS` | `1000` | Intervalo nominal entre ciclos |
| `PORT` | Não necessário | Não expõe listener HTTP |
| Rede | `client_net`, `internal: true` | Não recebe dados diretamente do DB |

Com `REQUEST_INTERVAL_MS=1000` os ciclos podem se sobrepor se a execução anterior demorar: revise esse comportamento antes de usar como medição de carga. Este tráfego pode gerar HTTP 422 e alertas de erro legítimos para simulação.

## Operação sem interromper o resto

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps load-generator
dc logs --tail=75 load-generator
# Parar apenas as operações sintéticas, sem desligar as APIs ou banco
dc stop load-generator
# Retomar depois quando desejado:
# dc start load-generator
```

Não execute em dados que precisem permanecer estáticos para testes. Se houver anomalia de saldos, preserve logs e investigue o ledger antes de limpar. Ver [playbook de transações](../../docs/playbooks/TRANSACOES_FALHANDO.md) e [runbook de testes](../../docs/runbooks/VALIDACAO_TESTES.md).
