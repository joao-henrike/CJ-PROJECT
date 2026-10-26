# Auto-scaler — Compose local e limites HA

O autoscaler escala serviços stateless e requer acesso privilegiado ao Docker.
Ele usa RPS agregado para frontend e APIs, e CPU agregada do cAdvisor por container
para firewall e gateway. Prometheus precisa estar saudável; métricas ausentes não
geram scale-down. O serviço sobe após duas janelas de carga alta, reduz após cinco
janelas de carga baixa e aplica cooldown de 120 s. Altera uma réplica por ciclo.

## Ativar em desenvolvimento

```bash
cd infra
docker compose --profile autoscaling up -d --build
docker compose logs -f autoscaler
```

A entrada local `edge-lb` publica apenas em loopback e não é uma camada HA.
Em cloud, o Application Load Balancer multi-AZ substitui `edge-lb` e distribui
tráfego entre firewall tasks em sub-redes privadas. Ver `infra/aws-ha/README.md`.

## Limites

O auto-scaler monta `/var/run/docker.sock`, equivalente a controle privilegiado
do host. Use só quando necessário; não exponha o socket por TCP. O Compose roda
em um host, não tem scheduler multi-host e não tolera perda da máquina.

PostgreSQL e os serviços stateful não são escalados como stateless. Alta
disponibilidade real de banco e observabilidade depende de infraestrutura própria.
