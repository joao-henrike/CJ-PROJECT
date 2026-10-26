# Experimento opcional — Docker Compose → Kubernetes local

## Escopo atual

A forma suportada de executar e demonstrar o Banco Aurora nesta fase é Docker
Compose no próprio PC. Use `docs/guia-de-instalacao-e-uso.md` para iniciar a stack.

Os arquivos de `k8s/` são manifests de referência para estudo; não são necessários
para a demonstração e ainda não foram validados como uma instalação funcional.
Este documento não orienta a publicação em registries remotos, a criação de
domínio público ou o uso de clusters gerenciados. Uma eventual migração para AWS
será uma fase independente e posterior, fora do escopo destes manifests locais.

## Diferenças de conceito

| Conceito | Docker Compose (atual) | Kubernetes local (experimento futuro) |
|---|---|---|
| Réplicas | `deploy.replicas` no Compose | `replicas` no Deployment |
| Balanceamento | Nginx e DNS dinâmico do Docker | `Service` interno do cluster |
| Roteamento HTTP | Nginx/firewall locais | Ingress local, se houver controller instalado |
| Auto-scaling | `apps/autoscaler` (RPS/CPU, histerese e cooldown) | HPA por CPU, se o `metrics-server` estiver configurado |
| Segredos | `infra/.env`, ignorado pelo Git | Secret local de teste; nunca reutilize segredos reais |
| Banco | PostgreSQL em container com volume | StatefulSet/PVC, ainda sem validação de recuperação local |

## O que preparar antes de testar localmente

1. Escolha uma distribuição Kubernetes local já instalada no PC. Este passo é
   opcional; não substitui nem é requisito para Docker Compose.
2. Revise cada manifest em `k8s/`: imagem, nomes de serviços, portas, volumes,
   probes, segredos e dependências de inicialização precisam corresponder ao
   estado atual dos serviços.
3. Construa as imagens no PC e carregue-as diretamente no cluster local, seguindo
   as instruções da distribuição escolhida. Não publique imagens para realizar
   a demonstração Compose atual.
4. Mantenha acesso somente local (por exemplo, port-forward/loopback) e não use
   um Ingress público. Confirme NetworkPolicies, PVCs e disponibilidade de cada
   componente antes de considerar o experimento funcional.
5. Execute testes de conectividade, migração de banco, backup/restauração e
   falha/recuperação de Pods.

## Limitações conhecidas

- A CI valida a sintaxe YAML, não confirma que esses manifests iniciam toda a
  aplicação em um cluster.
- Os manifests de observabilidade ainda não estão completos para Kubernetes.
  Prometheus, Grafana, Loki, Alloy e Zabbix executáveis fazem parte do Compose.
- HPA por CPU depende de `metrics-server`; autoscaling por RPS não está
  configurado nestes manifests.
- PersistentVolumeClaims e PodDisruptionBudgets não substituem backup/restauração
  nem garantem tolerância à falha do computador.
- Até que o experimento local seja validado de ponta a ponta, Docker Compose
  continua sendo o único caminho de execução documentado para esta fase.
