# Auto-scaler — operação segura e limites

O auto-scaler é opcional e só gerencia serviços stateless: frontend, auth-service,
accounts-api e payments-service. Conta containers em execução, exige targets
Prometheus saudáveis, soma o RPS de todas as réplicas descobertas por DNS-SD
e divide pelo número de containers em execução.

Sobe uma réplica após duas janelas acima do limiar; reduz após cinco janelas
abaixo do limiar e respeita cooldown de 120 segundos. Se todos os containers
pararem, tenta restaurar o mínimo. Cada serviço tem mínimo de duas réplicas.

## Iniciar e observar

Faça o build inicial e ative o perfil:

```bash
cd infra
docker compose --profile autoscaling up -d --build
docker compose logs -f autoscaler
```

Para conferir réplicas e alvos:

```bash
docker compose ps
curl -s 'http://localhost:9090/api/v1/targets?state=active'
```

## Limites e segurança

O container monta /var/run/docker.sock, equivalente a controle privilegiado
do host. Mantenha o perfil desativado quando não precisar de auto-scaling; nunca
exponha esse socket por TCP. O auto-scaler não constrói imagens: faça o build inicial.
Compose opera em um único host e não sobrevive à perda da máquina.

PostgreSQL, MySQL do Zabbix, Prometheus, Grafana e Loki não entram no auto-scaler:
têm estado e volumes e exigem replicação, quorum e armazenamento próprios. PostgreSQL
continua uma instância única no laboratório; esta stack não tem HA do banco.
