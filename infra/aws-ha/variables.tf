variable "aws_region" {
  description = "Regiao AWS."
  type        = string
  default     = "us-east-1"
}
variable "name_prefix" {
  description = "Prefixo dos recursos AWS."
  type        = string
  default     = "banco-aurora"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,24}$", var.name_prefix))
    error_message = "Use 3-25 caracteres: minusculas, numeros e hifens; comece com letra."
  }
}
variable "environment" {
  description = "Ambiente nas tags."
  type        = string
  default     = "production"
}
variable "vpc_cidr" {
  description = "CIDR privado da VPC."
  type        = string
  default     = "10.40.0.0/16"
}
variable "domain_name" {
  description = "Dominio DNS coberto pelo certificado ACM."
  type = string
  validation {
    condition     = can(regex("^[A-Za-z0-9][A-Za-z0-9.-]+[A-Za-z0-9]$", var.domain_name))
    error_message = "Informe um dominio DNS, sem protocolo ou caminho."
  }
}
variable "certificate_arn" {
  description = "ARN ACM validado na mesma regiao do ALB."
  type = string
  validation {
    condition     = can(regex("^arn:[^:]+:acm:[^:]+:[0-9]{12}:certificate/.+$", var.certificate_arn))
    error_message = "Informe um ARN de certificado ACM valido."
  }
}
variable "route53_zone_id" {
  description = "Hosted Zone opcional; vazio se o DNS for externo."
  type = string
  default = ""
}
variable "google_client_id" {
  description = "OAuth Client ID opcional do Google."
  type = string
  default = ""
}
variable "google_client_secret_arn" {
  description = "ARN do segredo Google Client Secret; vazio desativa OAuth Google."
  type = string
  default = ""
}
variable "db_app_password_secret_arn" {
  description = "ARN Secrets Manager; SecretString contem somente a senha bank_app."
  type = string
  sensitive = true
}
variable "db_exporter_password_secret_arn" {
  description = "ARN Secrets Manager; SecretString contem somente a senha prometheus_exporter."
  type = string
  sensitive = true
}
variable "jwt_secret_arn" {
  description = "ARN Secrets Manager; SecretString contem somente JWT_SECRET."
  type = string
  sensitive = true
}
variable "db_master_username" {
  description = "Usuario administrador inicial do RDS."
  type = string
  default = "bank_admin"
}
variable "db_name" {
  description = "Nome do database inicial."
  type = string
  default = "banco_aurora"
}
variable "db_instance_class" {
  description = "Classe da instancia RDS PostgreSQL Multi-AZ."
  type = string
  default = "db.t4g.large"
}
variable "db_allocated_storage" {
  description = "Storage inicial RDS em GiB."
  type = number
  default = 50
}
variable "db_max_allocated_storage" {
  description = "Limite de autoscaling do storage RDS em GiB."
  type = number
  default = 250
}
variable "postgres_engine_version" {
  description = "Opcional; vazio usa a versao default suportada pela AWS."
  type = string
  default = ""
}
variable "enable_application" {
  description = "Cria as ECS services somente depois das migrations; habilite no segundo apply."
  type        = bool
  default     = false
}
variable "image_tag" {
  description = "Tag imutavel das imagens ECR; use SHA do commit."
  type = string
  default = "bootstrap"
}
variable "enable_waf" {
  description = "Anexa AWS WAF ao ALB."
  type = bool
  default = true
}
variable "waf_rate_limit_per_5m" {
  description = "Limite de requisicoes por IP observado pelo AWS WAF."
  type = number
  default = 10000
  validation {
    condition     = var.waf_rate_limit_per_5m >= 100 && var.waf_rate_limit_per_5m <= 20000000
    error_message = "O limite WAF deve estar entre 100 e 20.000.000."
  }
}
variable "allowed_ingress_cidrs" {
  description = "CIDRs autorizados na borda publica."
  type = list(string)
  default = ["0.0.0.0/0"]
}
variable "alert_email" {
  description = "Email opcional de alertas SNS; a subscription precisa ser confirmada."
  type = string
  default = ""
}
