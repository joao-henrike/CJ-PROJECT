# Banco Aurora — alta disponibilidade multi-AZ na AWS

Este módulo Terraform define infraestrutura real de HA para o ambiente cloud. Ele **não cria recursos até você executar `terraform apply`** com credenciais AWS autorizadas.

## Topologia

- ALB em duas AZs públicas, HTTPS via ACM, HTTP redirecionado para HTTPS, AWS WAF (regras gerenciadas + limite por IP), logs de acesso cifrados no S3.
- VPC em duas AZs, tasks e banco em sub-redes privadas, NAT Gateway por AZ, grupos de segurança separados e Cloud Map para discovery dos upstreams.
- ECS Fargate executa firewall (2+), gateway (2+), standby, frontend e APIs. Service Auto Scaling usa CPU nas tasks stateless e requests/target no firewall; deployments têm circuit breaker/rollback e rebalanceamento entre AZs.
- RDS PostgreSQL Multi-AZ, storage cifrado, backups automáticos por 14 dias, crescimento limitado, senha master gerenciada pelo RDS/Secrets Manager e logs no CloudWatch.
- CloudWatch Container Insights, logs de cada serviço, alarmes CPU/5xx/conexões, SNS opcional, VPC Flow Logs e logs ALB no S3.

Este perfil é a base de HA da aplicação e do banco. O stack self-hosted Prometheus/Grafana/Loki/Zabbix do Compose ainda **não está implantado em modo HA nesta configuração AWS**; a observabilidade cloud inicial usa CloudWatch. Não seria correto chamar os sistemas de logs/monitoramento de active-active por simplesmente aumentar replicas.

## Pré-requisitos

1. AWS CLI autenticado por SSO/role com permissões de VPC, ECS/Fargate, RDS, ALB, WAFv2, Cloud Map, ECR, S3, Secrets Manager, CloudWatch Logs, IAM e SNS.
2. Terraform >=1.8, Docker e `jq`.
3. Domínio público e certificado ACM validado **na mesma região do ALB**. Route 53 é opcional; se o DNS for externo, crie o alias/CNAME manualmente.
4. Crie três segredos no Secrets Manager com `SecretString` contendo apenas o valor: senha `bank_app`, senha `prometheus_exporter` e `JWT_SECRET`. OAuth Google é opcional.
5. Configure backend remoto cifrado e bloqueado para Terraform state antes de produção.

## Provisionamento com gate de migrations

ECR precisa conter as imagens antes de o ECS subir as tasks. O primeiro apply cria só os repositórios:

```bash
cd infra/aws-ha
cp terraform.tfvars.example terraform.tfvars
# Edite dominio, ARN ACM, ARNs dos segredos e Route 53 opcional.
terraform init
terraform fmt -recursive
terraform validate
terraform apply -target=aws_ecr_repository.images
```

Publique imagens usando tag imutável (SHA do commit):

```bash
IMAGE_TAG="$(git rev-parse --short HEAD)" ./publish-images.sh
terraform plan -var="image_tag=$(git rev-parse --short HEAD)"
terraform apply -var="image_tag=$(git rev-parse --short HEAD)"
```

Depois do publish, crie a VPC, RDS, ALB, IAM, Cloud Map e task definitions com os serviços de aplicação **desativados**. O DNS Route 53 também fica sem publicar o nome de produção até a flag ser ligada:

```bash
TAG="$(git rev-parse --short HEAD)"
terraform plan -var="image_tag=$TAG" -var="enable_application=false"
terraform apply -var="image_tag=$TAG" -var="enable_application=false"
```

Inicialize o schema como task isolada em sub-redes privadas. Ela aplica `db/init/*.sql` em ordem, sem expor uma porta administrativa:

```bash
./bootstrap-db.sh
```

Só depois que a task de migrations concluir com código zero, habilite ECS services, autoscaling e o registro DNS:

```bash
terraform plan -var="image_tag=$TAG" -var="enable_application=true"
terraform apply -var="image_tag=$TAG" -var="enable_application=true"
aws elbv2 describe-target-health --target-group-arn "$(terraform output -raw firewall_target_group_arn)"
aws ecs list-services --cluster "$(terraform output -raw ecs_cluster_name)"
```

Se usar Route 53, o módulo cria o registro A Alias. Sem Route 53, publique um alias/CNAME para o ALB no provedor de DNS.

## Limites e operação

- RDS Multi-AZ de instância tem um writer e um standby para failover; o standby não serve leituras. O failover pode interromper conexões, e pools precisam reconectar. Não prometa zero downtime em toda falha.
- Para leituras distribuídas, avalie RDS Multi-AZ DB cluster ou Aurora PostgreSQL e endpoints reader/writer; PostgreSQL não é stateless.
- Escala por CPU/RPS não remove gargalos de banco. Teste carga, pool/conexões, CPU RDS e 5xx antes de selecionar classes e limites.
- WAF aplica rate-limit centralizado, ao contrário de rate-limit Nginx independente por réplica.
- RDS, NAT Gateways por AZ, ALB, Fargate, WAF e logs têm custo contínuo relevante. Sempre revise `terraform plan` e a estimativa de custo.
- Proteção contra deleção habilitada: planeje snapshots, retenção e procedimentos de retirada antes de alterar ou destruir recursos.
