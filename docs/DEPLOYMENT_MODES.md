# CJ Bank — modos de implantação, opcionais e referências

## 1. Runtime suportado pela documentação principal: Docker Compose

Fonte: `infra/docker-compose.yml` + `infra/.env.example`. Todos os recursos são **containers no host**, com bridges Docker locais e volumes nomeados. Não há declaração de infraestrutura AWS, ECS, Terraform, ALB, RDS, VPC ou ECR neste repositório.

**Padrão:** firewall, gateway, gateway-standby, frontend (2 réplicas), auth-service (2), accounts-api (2), payments-service (2), load-generator, MariaDB, Zabbix PostgreSQL/Server/Web/Agent/Bootstrap, Prometheus, Alertmanager, node-exporter, cAdvisor, Grafana, Loki e Alloy.

**Perfil `mobile`:** `apps/mobile`, Expo/Metro na porta 8081 (host) e dependência do endereço de API acessível ao aparelho. Expo Go não executa NFC nativo, que requer *development build*. **Não** é processador de pagamentos EMV.

**Perfil `autoscaling`:** `apps/autoscaler`, lê métricas Prometheus, consulta `docker compose ps` e altera réplicas com `docker compose up --scale`. Monta socket Docker e código do projeto somente-leitura. Pode exigir revisão do contexto do Compose; não constrói imagens. Revise a segurança antes de ativar.

**Testes isolados:** `infra/docker-compose.test.yml` cria MariaDB efêmero e serviço de testes backend; não reutilize o banco persistente do runtime como fixture.

## 2. Kubernetes: manifests de referência

Fonte: `k8s/00-namespace.yaml` até `k8s/07-pix-ingress.yaml`. Incluem namespace, Secret exemplo, ConfigMap, StatefulSet MariaDB com PVC, Deployments/Services/HPA das APIs e frontend, Ingress e Ingress Pix separado. Contêm placeholders `SEU_REGISTRY` e `SEU_DOMINIO`.

**Não está comprovado:** deploy num cluster real, TLS de Ingress, políticas NetworkPolicy, configuração de metrics-server, monitoração equivalente e PostgreSQL/Zabbix dentro do cluster. Os manifests não equivalem à stack Compose completa. Não inclua como containers Kubernetes operacionais no diagrama principal.

**Observação:** `k8s/01-secrets.example.yaml` é **template**, nunca inserir valores reais versionados; base64 não é criptografia.

## 3. Código auxiliar que não é runtime principal

`apps/portal/` contém um servidor Express e assets, mas a stack `infra/docker-compose.yml` referencia `apps/frontend/`, não esse servidor. Não contar `portal` como container ativo ou gateway adicional sem nova configuração.

## 4. Matriz de portabilidade

| Aspecto | Compose principal | Kubernetes de referência |
| --- | --- | --- |
| Ambiente | Host Docker | Cluster ainda não validado |
| DNS e serviços | Bridge + Docker DNS | Services e DNS do cluster |
| Entrada | firewall → gateway/standby | Ingress (sem TLS pronto) |
| Escala | `deploy.replicas` e autoscaler opcional | Deployments + HPA (metrics-server) |
| Banco transacional | MariaDB 11.4 único | StatefulSet MariaDB único |
| Zabbix PostgreSQL | Ativo no Compose | Ausente do conjunto de manifests |
| Observabilidade | Prometheus, Grafana, Loki, Alloy, Alertmanager, Zabbix | Não coberta integralmente |
| Segredos | `infra/.env` | Secret exemplo + ConfigMap |
| Mobile | Perfil Expo | Fora dos manifests |

Leia [arquitetura](ARCHITECTURE_CURRENT.md), [runbook](OPERATIONS_RUNBOOK.md) e [migração Kubernetes](kubernetes-migration.md).
