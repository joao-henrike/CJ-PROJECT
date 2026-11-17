# CJ Bank — modos de implantação, opcionais e referências

## 1. Runtime suportado pela documentação principal: Docker Compose

Fonte: `infra/docker-compose.yml` + `infra/.env.example`. Todos os recursos são **containers no host**, com bridges Docker locais e volumes nomeados. Não há declaração de infraestrutura AWS, ECS, Terraform, ALB, RDS, VPC ou ECR neste repositório.

**Padrão:** firewall, gateway, gateway-standby, frontend (2 réplicas), auth-service (2), accounts-api (2), payments-service (2), load-generator, MariaDB, Zabbix PostgreSQL/Server/Web/Agent/Bootstrap, Prometheus, Alertmanager, node-exporter, cAdvisor, Grafana, Loki e Alloy.

**Perfil `mobile`:** `apps/mobile`, Expo/Metro na porta 8081 (host) e dependência do endereço de API acessível ao aparelho. Expo Go não executa NFC nativo, que requer *development build*. **Não** é processador de pagamentos EMV.

**Perfil `autoscaling`:** `apps/autoscaler`, lê métricas Prometheus, consulta `docker compose ps` e altera réplicas com `docker compose up --scale`. Monta socket Docker e código do projeto somente-leitura. Pode exigir revisão do contexto do Compose; não constrói imagens. Revise a segurança antes de ativar.

**Testes isolados:** `infra/docker-compose.test.yml` cria MariaDB efêmero e serviço de testes backend; não reutilize o banco persistente do runtime como fixture.

## 1A. HTTPS local personalizado no Debian — modo observado em 14/11/2026

**Recomendado para o laboratório web atual:** `bash scripts/up-cjbank-local.sh` após configurar `infra/.env`. Usa Compose base + overlays `https` e `security`; publica somente a borda da aplicação em `127.0.0.1:443`, com `tls-edge` Nginx terminando TLS. `cjbank.com` resolve via `/etc/hosts` local; certificados vêm da CA privada do projeto, confiada automaticamente no Debian e perfis Firefox/NSS existentes. Não é DNS público, nem domínio adquirido, nem solução de certificados pública. A borda HTTP 8080/8090 deixa de estar publicada no host ao usar o overlay HTTPS.

**Alternativa histórica:** `bash scripts/up-https.sh` com `HTTPS_PORT=8443` para `https://localhost:8443`; é **outra configuração** da porta, não endpoint simultâneo garantido. `infra/.env.example` mantém exemplos de modo base/legado para novos ambientes.

**Evidência:** `openssl verify -verify_hostname cjbank.com` e `curl` sem `-k` passaram; frontend e APIs retornaram 200. Login/Firefox no domínio novo e testes mobile não foram comprovados. Veja [guia HTTPS com validações](https-local.md).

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
| Entrada | HTTPS `tls-edge:443` → firewall:8082 → gateway (modo `cjbank.com`); HTTP firewall:8080/8090 somente no modo base | Ingress (sem TLS pronto) |
| Escala | `deploy.replicas` e autoscaler opcional | Deployments + HPA (metrics-server) |
| Banco transacional | MariaDB 11.4 único | StatefulSet MariaDB único |
| Zabbix PostgreSQL | Ativo no Compose | Ausente do conjunto de manifests |
| Observabilidade | Prometheus, Grafana, Loki, Alloy, Alertmanager, Zabbix | Não coberta integralmente |
| Segredos | `infra/.env` | Secret exemplo + ConfigMap |
| Mobile | Perfil Expo | Fora dos manifests |

Leia [arquitetura](../ARCHITECTURE_CURRENT.md), [runbook](../OPERATIONS_RUNBOOK.md) e [migração Kubernetes](../kubernetes-migration.md).
