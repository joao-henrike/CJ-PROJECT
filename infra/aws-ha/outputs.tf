output "aws_region" {
  value = var.aws_region
}
output "name_prefix" {
  value = var.name_prefix
}
output "application_url" {
  description = "URL HTTPS da aplicacao."
  value       = "https://${var.domain_name}"
}
output "load_balancer_dns_name" {
  description = "DNS tecnico do ALB multi-AZ."
  value       = aws_lb.main.dns_name
}
output "firewall_target_group_arn" {
  value = aws_lb_target_group.firewall.arn
}
output "ecr_repository_urls" {
  description = "Mapa dos repositorios ECR."
  value       = { for name, repository in aws_ecr_repository.images : name => repository.repository_url }
}
output "ecs_cluster_name" {
  value = aws_ecs_cluster.main.name
}
output "db_migration_task_definition_arn" {
  value = aws_ecs_task_definition.db_migrations.arn
}
output "private_subnet_ids" {
  value = local.private_subnet_ids
}
output "migration_security_group_id" {
  value = aws_security_group.app.id
}
output "database_endpoint" {
  description = "Endpoint DNS do primario RDS; mantem-se apos failover."
  value       = aws_db_instance.bank.address
}
output "alb_logs_bucket" {
  value = aws_s3_bucket.alb_logs.bucket
}
output "sns_alert_topic_arn" {
  value = aws_sns_topic.alerts.arn
}
