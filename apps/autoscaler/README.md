# Auto-scaler — como funciona e limitações conhecidas

## Mecanismo

O autoscaler roda **fora dos contêineres, no host**. Ele usa o Docker CLI/Compose
que o operador já possui e nunca recebe `/var/run/docker.sock` dentro de um
container. Isso reduz o impacto de um eventual comprometimento do processo.
A cada ciclo (`POLL_INTERVAL_MS`):

1. Consulta o Prometheus: `sum(rate(bank_http_requests_total{servico="X"}[1m]))`
2. Consulta o número real de réplicas no ar (`docker compose ps`, não um
   contador em memória — reflete intervenção manual também)
3. Calcula requisições/segundo **por réplica**
4. Se ultrapassar `SCALE_UP_RPS_PER_REPLICA` e houver espaço até o `max`
   configurado, escala +1. Se cair abaixo de `SCALE_DOWN_RPS_PER_REPLICA` e
   estiver acima do `min`, escala -1.
5. Executa `docker compose up -d --scale <serviço>=<N> --no-recreate
   <serviço>` de verdade.

## Execução segura e limitação conhecida

O autoscaler **nunca builda nem rebuilda** imagens — só escala serviços cuja
imagem já existe. Primeiro suba a stack com:

```bash
docker compose -f infra/docker-compose.yml up -d --build
```

Depois, na raiz do repositório, execute:

```bash
node apps/autoscaler/index.js
```

Por padrão, o processo usa `PROMETHEUS_URL=http://127.0.0.1:9090` e resolve o
`infra/docker-compose.yml` a partir do diretório atual. O usuário do host precisa
ter acesso normal ao Docker Engine; não há socket montado em nenhum container.

Para Kubernetes, prefira HPA/KEDA em vez de transportar acesso administrativo
ao Docker para dentro de aplicações.
