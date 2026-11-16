# Kubernetes — manifests de referência (NÃO implantados automaticamente)

> Os oito manifests `k8s/*.yaml` são uma **proposta de migração** separada do Docker Compose. Eles não comprovam um cluster provisionado, deployment saudável, TLS de produção nem alta disponibilidade. **Não execute `kubectl apply -f k8s/` indiscriminadamente.**

## Componentes versionados

| Manifest | Conteúdo | Estado de uso |
| --- | --- | --- |
| [`00-namespace.yaml`](00-namespace.yaml) | Namespace `banco-aurora` | Declarativo |
| [`01-secrets.example.yaml`](01-secrets.example.yaml) | Modelo Secret Opaque de credenciais | **Valores vazios**, não aplicar como credenciais reais |
| [`02-configmap.yaml`](02-configmap.yaml) | `banco-aurora-config`: nome do banco, JWT TTL, callback | URLs `SEU_DOMINIO` são placeholders |
| [`03-mariadb.yaml`](03-mariadb.yaml) | MariaDB 11.4 StatefulSet/Service com PVC `2Gi` | Uma réplica, **sem HA** |
| [`04-backend-services.yaml`](04-backend-services.yaml) | Auth, Accounts e Payments Deployment/Service/HPA CPU | Imagens `SEU_REGISTRY/...:latest` não existem no repositório |
| [`05-frontend.yaml`](05-frontend.yaml) | Frontend Deployment/Service/HPA CPU | Imagem placeholder |
| [`06-ingress.yaml`](06-ingress.yaml) | Nginx Ingress principal, regex e rewrite de rotas | Exige Ingress Controller real |
| [`07-pix-ingress.yaml`](07-pix-ingress.yaml) | Roteamento `/api/pix` para `/pix` em Accounts | Exige Ingress compatível |

## Recursos e dependências

- `auth-service` HPA: mínimo 2, máximo 4, utilização CPU alvo 70%.
- `accounts-api` HPA: mínimo 2, máximo 6, CPU alvo 70%.
- `payments-service` HPA: mínimo 1, máximo 3, CPU alvo 70%.
- `frontend` HPA: mínimo 2, máximo 4, CPU alvo 70%.
- Os HPA dependem de **Metrics Server** e métrica de CPU funcional; não equivalem ao `apps/autoscaler` do Compose.
- MariaDB usa `banco-aurora-secrets`, `banco-aurora-config` e um ConfigMap referenciado como `db-init-scripts`. **Esse ConfigMap não é fornecido pelos oito manifests**, portanto o StatefulSet não está autossuficiente.
- Imagens `SEU_REGISTRY/` e URL `SEU_DOMINIO` são placeholders e precisam de preparação explícita.
- Falta verificar TLS/Secret TLS/Ingress, backup de volumes, política de rede, isolamento dos Secrets, observabilidade, migração da base e rollback.
- Um Secret Kubernetes `Opaque` é codificado em base64, **não** criptografado automaticamente em repouso por esse formato. Planeje armazenamento seguro e políticas de acesso.

## Verificação somente estática (sem aplicar recursos)

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
find k8s -maxdepth 1 -type f -name '*.yaml' -print | sort
grep -R -nE 'SEU_REGISTRY|SEU_DOMINIO|db-init-scripts' k8s/
# Em um host com kubectl configurado e autorização de cluster:
# kubectl apply --dry-run=client -f k8s/03-mariadb.yaml
```

**Não aplicar o modelo `01-secrets.example.yaml` em um cluster.** Antes de uma migração real, criar plano com design da infraestrutura, Secrets, PVC, Ingress/TLS e testes de restauração. Ver [modos de deployment](../docs/DEPLOYMENT_MODES.md), [segurança](../docs/SECURITY_BOUNDARIES.md) e [runbook de deploy Compose](../docs/runbooks/DEPLOY_ATUALIZACAO.md).
