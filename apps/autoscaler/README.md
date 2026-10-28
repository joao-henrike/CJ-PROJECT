# Autoscaler — configuração e limites

O autoscaler é um serviço Node.js opcional no Compose. Consulta a taxa de requisições no Prometheus, lê a contagem real de réplicas via Compose e chama docker compose up --scale.

## Execução

O serviço usa o perfil Compose autoscaling e não inicia com a stack padrão. Construa as imagens antes; o autoscaler não faz build/rebuild.

~~~bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build
sudo docker compose --profile autoscaling --env-file infra/.env -f infra/docker-compose.yml up -d --build autoscaler
sudo docker compose --profile autoscaling --env-file infra/.env -f infra/docker-compose.yml logs -f autoscaler
~~~

## Mecanismo

Consulta PromQL equivalente a:

~~~promql
sum(rate(bank_http_requests_total{servico="accounts-api"}[1m]))
~~~

Divide RPS pelo número real de réplicas; acima do limiar sobe uma réplica até o máximo e abaixo do limiar reduz até o mínimo.

| Variável | Padrão no Compose | Função |
|---|---|---|
| PROMETHEUS_URL | http://prometheus:9090 | Consulta Prometheus |
| COMPOSE_PROJECT_DIR | /workspace/infra | Diretório Compose no container |
| POLL_INTERVAL_MS | 20000 | Ciclo de 20 s |
| SERVICES | accounts-api:2:6,auth-service:2:4,payments-service:1:3,frontend:2:4 | Serviço:mínimo:máximo |
| SCALE_UP_RPS_PER_REPLICA | 5 | Limiar de subida |
| SCALE_DOWN_RPS_PER_REPLICA | 1 | Limiar de descida |

## Limites e segurança

- Só escala imagens construídas; nunca faz build/rebuild.
- Monta /var/run/docker.sock, que dá acesso muito privilegiado ao daemon/host. Mantenha o perfil desligado fora de testes.
- Depende de bank_http_requests_total e label servico alinhada aos nomes em SERVICES. Sem métricas/réplicas, registra aviso e pula a decisão.
- Escala serviços Compose, não PostgreSQL; não provê HA.
- HPA Kubernetes usa CPU e não equivale à política RPS do autoscaler Compose.