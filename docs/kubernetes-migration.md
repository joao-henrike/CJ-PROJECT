# Caminho de evolução — Docker Compose → Kubernetes

> **Documentação técnica consolidada (03/11/2026):** [índice atualizado, diagramas Draw.io, operação, serviços, segurança e validação](../docs/README.md). Este guia histórico/especializado permanece disponível e foi preservado.

A configuração operacional documentada do projeto usa Docker Compose. Há réplicas para
alguns serviços e balanceamento dinâmico, mas o MariaDB continua sendo uma instância
única e o `gateway-standby` exige failover manual. Os manifests em `k8s/` são um
caminho de evolução/referência para Kubernetes, não uma implantação já validada em
cluster real. Foram pensados inicialmente para o **Container Cluster da Binario Cloud**,
mas precisam ser conferidos e ajustados ao cluster escolhido.

## O que muda de um lado pro outro

| Conceito | Docker Compose (agora) | Kubernetes (`k8s/`) |
|---|---|---|
| Redundância | `deploy.replicas` no compose | `replicas` no Deployment |
| Load balancing | Nginx + `resolver` dinâmico do Docker DNS | `Service` (nativo do cluster) |
| Roteamento por caminho | `location /api/...` no nginx.conf | `Ingress` |
| Auto-scaling | `apps/autoscaler` (lê Prometheus, chama `docker compose --scale`) | `HorizontalPodAutoscaler` (nativo, baseado em CPU) |
| Segredos | `infra/.env` | `Secret` (`k8s/01-secrets.example.yaml`) |
| Banco de dados | contêiner único + volume | `StatefulSet` + `PersistentVolumeClaim` |

A lógica de aplicação (os pacotes Python de cada serviço em `apps/backend/*`)
**não muda nada** — é o mesmo código, só a forma de orquestrar que troca. Isso é
proposital: a separação em `apps/frontend/` e `apps/backend/*` já foi feita
pensando nessa portabilidade.

## Como migrar, passo a passo

1. **Publique as imagens num registry** (Docker Hub, GitHub Container
   Registry, ou o registry do próprio Binario Cloud):
   ```bash
   # backend Python: o contexto de build é apps/backend (a lib compartilhada fica fora da pasta do serviço)
   docker build -f apps/backend/accounts-api/Dockerfile -t SEU_REGISTRY/banco-aurora-accounts-api:latest apps/backend
   docker push SEU_REGISTRY/banco-aurora-accounts-api:latest
   # repita para auth-service e payments-service (o frontend segue: docker build apps/frontend)
   ```
2. **Edite os manifests**: troque todo `SEU_REGISTRY/...` pelas imagens
   reais publicadas, e `SEU_DOMINIO` pela URL pública do cluster.
3. **Crie os segredos** (nunca commite valores reais):
   ```bash
   cp k8s/01-secrets.example.yaml k8s/01-secrets.yaml
   # edite k8s/01-secrets.yaml com os valores em base64:
   #   echo -n 'valor-real' | base64
   ```
4. **Configure as credenciais e crie o ConfigMap do schema MariaDB**:
   ```bash
   kubectl create namespace banco-aurora
   # Preencha k8s/01-secrets.yaml com valores base64: MARIADB_ROOT_PASSWORD,
   # DB_APP_PASSWORD (hexadecimal), ZABBIX_MARIADB_MONITOR_PASSWORD (hexadecimal),
   # JWT_SECRET e os segredos opcionais necessários.
   kubectl create configmap db-init-scripts --from-file=db/mariadb -n banco-aurora
   ```
   Os scripts da pasta `db/mariadb` só inicializam um volume MariaDB vazio. Eles não importam dados de um banco PostgreSQL.
5. **Aplique tudo, na ordem dos números do arquivo**:
   ```bash
   kubectl apply -f k8s/00-namespace.yaml
   kubectl apply -f k8s/01-secrets.yaml
   kubectl apply -f k8s/02-configmap.yaml
   kubectl apply -f k8s/03-mariadb.yaml
   kubectl apply -f k8s/04-backend-services.yaml
   kubectl apply -f k8s/05-frontend.yaml
   kubectl apply -f k8s/06-ingress.yaml
   ```
6. **Confirme**:
   ```bash
   kubectl get pods -n banco-aurora
   kubectl get hpa -n banco-aurora        # ver o auto-scaling nativo
   kubectl get ingress -n banco-aurora    # pegar o endereço publico
   ```

## O que ainda falta nos manifests (honestidade, não escondido)

- **Monitoramento (Prometheus/Grafana/Loki/Alertmanager)** ainda não tem
  YAML pronto aqui — o padrão é idêntico ao que já existe (Deployment +
  Service + ConfigMap com os arquivos que já estão em `monitoring/` e
  `logging/`), só não foi escrito porque o retorno de fazer isso sem um
  cluster real pra testar contra era baixo. É o próximo item natural.
- **HPA por CPU precisa do `metrics-server`** rodando no cluster — no
  Container Cluster da Binario Cloud isso normalmente já vem habilitado;
  em outro cluster, confirme com `kubectl top nodes` antes de aplicar os
  HPAs.
- **TLS/HTTPS** não está configurado no Ingress — depende de como o
  Container Cluster expõe certificado (normalmente via annotation do
  ingress controller ou um `cert-manager`).
- Os manifests são uma referência de migração e não foram testados contra um cluster real. Confirme a sintaxe e os valores no seu ambiente antes de depender deles.
- O StatefulSet usa o nome `mariadb` para criar um PVC distinto do antigo exemplo PostgreSQL (`data-db-0`). Não conecte o novo serviço a um volume PostgreSQL nem remova volumes antigos sem backup e decisão explícita.
- Este conjunto de manifests não implanta a stack de observabilidade nem o PostgreSQL dedicado que o Zabbix usa no Compose. O PostgreSQL que permanece no Compose é apenas o banco de metadados/histórico do Zabbix; o banco transacional da aplicação é MariaDB.
