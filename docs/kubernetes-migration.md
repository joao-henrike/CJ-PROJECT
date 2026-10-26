# Caminho de evolução — Docker Compose → Kubernetes

Este projeto roda hoje em Docker Compose, já com redundância real (réplicas,
load balancing dinâmico, auto-scaler próprio — ver `docs/architecture.md`).
Os manifests em `k8s/` são o próximo degrau, pensados especificamente para
o **Container Cluster da Binario Cloud** (Kubernetes gerenciado, com
auto-scaling e alta disponibilidade nativos — a mesma plataforma que o
manual do curso já recomenda), mas funcionam em qualquer cluster K8s
padrão.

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
4. **Crie o ConfigMap dos scripts de inicialização do banco**:
   ```bash
   kubectl create namespace banco-aurora
   kubectl create configmap db-init-scripts --from-file=db/init -n banco-aurora
   # Os scripts 004/005 adicionam idempotência e criam o usuário SQL restrito.
   ```
5. **Aplique tudo, na ordem dos números do arquivo**:
   ```bash
   kubectl apply -f k8s/00-namespace.yaml
   kubectl apply -f k8s/01-secrets.yaml
   kubectl apply -f k8s/02-configmap.yaml
   kubectl apply -f k8s/03-postgres.yaml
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
- **TLS/HTTPS** está preparado no Ingress com o Secret `banco-aurora-tls`, mas
  esse Secret precisa existir no namespace. Configure `SEU_DOMINIO` nos
  manifests e crie o Secret com certificado/chave fornecidos pela plataforma
  ou por um `cert-manager` antes de expor o serviço.
- Em uma base PostgreSQL já inicializada, aplique `004_transaction_safety.sql` e execute
  `005_app_role.sh`; scripts de inicialização não são repetidos para volumes existentes.
- Nenhum destes manifests foi testado contra um cluster real (este
  ambiente de desenvolvimento não tem acesso a Kubernetes) — a sintaxe foi
  validada, a lógica segue os padrões documentados do K8s, mas o primeiro
  `kubectl apply` de vocês é também o primeiro teste de verdade. Reserve
  tempo pra isso antes de depender disso numa apresentação.
