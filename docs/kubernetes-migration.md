# Evolução — Docker Compose para Kubernetes

O runtime de referência é Docker Compose. A pasta k8s contém manifests para migração, não uma instalação pronta nem validada num cluster real.

## O que existe

- Namespace banco-aurora e exemplos de Secret/ConfigMap.
- PostgreSQL transacional, Deployments/Services de auth-service, accounts-api, payments-service e frontend.
- HPA baseado em CPU.
- Ingress principal com rewrite dos prefixos e Ingress separado para Pix preservar /pix no accounts-api.
- Probes HTTP em alguns serviços.

O Compose inclui mais componentes: firewall/gateways, load-generator, Prometheus, Grafana, Alertmanager, cAdvisor, node-exporter, Loki, Alloy, Zabbix/Agent 2/bootstrap e autoscaler opcional. Os manifests não provisionam toda a observabilidade automaticamente.

## Diferenças e limites

| Compose | Kubernetes |
|---|---|
| Gateway Nginx resolve nomes Docker | Services Kubernetes fazem descoberta/balanceamento |
| Autoscaler opcional usa RPS e Compose | HPA usa CPU |
| Portas presas ao loopback; standby manual | Ingress depende de controller/domínio/TLS |
| Redes declaradas no Compose | NetworkPolicies precisam ser configuradas |

HPA por CPU não equivale à política por RPS. Nenhuma das opções fornece HA ao PostgreSQL. O gateway standby Compose é manual, não failover automático.

## Migração sugerida

1. Leia infra/docker-compose.yml, docs/architecture.md e docs/current-state.md.
2. Publique imagens e substitua SEU_REGISTRY/... por tags imutáveis.
3. Crie Secrets reais fora do Git; k8s/01-secrets.example.yaml é apenas exemplo.
4. Revise DB_*, JWT_SECRET, OAuth, MFA, SMS e variáveis por serviço.
5. Configure storage, backup/restore, requests/limits, probes, NetworkPolicies e permissões.
6. Configure ingressClassName, domínio, TLS, trusted proxies, rate limit e exposição de observabilidade.
7. Valide rewrite /api/pix/(...) -> /pix/(...) no accounts-api.
8. Aplique em namespace de teste e valide rotas, autenticação, migração e rollback com backup.

## Pendências para deployment completo

Imagens publicadas/tags; gestão/rotação de segredos; domínio/TLS; NetworkPolicies; storage/backup/restore; observabilidade completa; testes reais de scaling/queda de pod/banco/Ingress; estratégia de HA PostgreSQL.