data "aws_caller_identity" "current" {}
data "aws_availability_zones" "available" { state = "available" }

locals {
  prefix = var.name_prefix
  azs    = slice(data.aws_availability_zones.available.names, 0, 2)
  az_map = { for index, az in local.azs : az => index }
  public_subnet_ids  = [for az in local.azs : aws_subnet.public[az].id]
  private_subnet_ids = [for az in local.azs : aws_subnet.private[az].id]
  discovery_names = toset(["gateway", "gateway-standby", "frontend", "auth-service", "accounts-api", "payments-service"])
  discovery_fqdns = { for service in local.discovery_names : service => "${service}.${var.name_prefix}.internal" }

  service_specs = {
    firewall = {
      image = "firewall", port = 80, cpu = 512, memory = 1024
      desired = 2, min = 2, max = 6, security_group = "firewall"
      discovery = null, attach_alb = true
      health_command = ["CMD-SHELL", "wget -q --spider http://127.0.0.1/firewall-health || exit 1"]
      environment = [
        { name = "DNS_RESOLVER", value = "169.254.169.253" },
        { name = "GATEWAY_HOST", value = local.discovery_fqdns["gateway"] },
        { name = "GATEWAY_STANDBY_HOST", value = local.discovery_fqdns["gateway-standby"] },
        { name = "TRUSTED_PROXY_CIDR", value = var.vpc_cidr }
      ]
      secrets = []
    }
    gateway = {
      image = "gateway", port = 80, cpu = 512, memory = 1024
      desired = 2, min = 2, max = 6, security_group = "gateway"
      discovery = "gateway", attach_alb = false
      health_command = ["CMD-SHELL", "wget -q --spider http://127.0.0.1/gateway-health || exit 1"]
      environment = [
        { name = "DNS_RESOLVER", value = "169.254.169.253" },
        { name = "FRONTEND_HOST", value = local.discovery_fqdns["frontend"] },
        { name = "AUTH_SERVICE_HOST", value = local.discovery_fqdns["auth-service"] },
        { name = "ACCOUNTS_API_HOST", value = local.discovery_fqdns["accounts-api"] },
        { name = "PAYMENTS_SERVICE_HOST", value = local.discovery_fqdns["payments-service"] },
      ]
      secrets = []
    }
    gateway-standby = {
      image = "gateway", port = 80, cpu = 256, memory = 512
      desired = 1, min = 1, max = 1, security_group = "gateway"
      discovery = "gateway-standby", attach_alb = false
      health_command = ["CMD-SHELL", "wget -q --spider http://127.0.0.1/gateway-health || exit 1"]
      environment = [
        { name = "DNS_RESOLVER", value = "169.254.169.253" },
        { name = "FRONTEND_HOST", value = local.discovery_fqdns["frontend"] },
        { name = "AUTH_SERVICE_HOST", value = local.discovery_fqdns["auth-service"] },
        { name = "ACCOUNTS_API_HOST", value = local.discovery_fqdns["accounts-api"] },
        { name = "PAYMENTS_SERVICE_HOST", value = local.discovery_fqdns["payments-service"] },
      ]
      secrets = []
    }
    frontend = {
      image = "frontend", port = 3000, cpu = 512, memory = 1024
      desired = 2, min = 2, max = 8, security_group = "app"
      discovery = "frontend", attach_alb = false
      health_command = ["CMD-SHELL", "node -e \"fetch('http://127.0.0.1:3000/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))\""]
      environment = [{ name = "PORT", value = "3000" }]
      secrets = []
    }
    auth-service = {
      image = "auth-service", port = 3000, cpu = 512, memory = 1024
      desired = 2, min = 2, max = 6, security_group = "app"
      discovery = "auth-service", attach_alb = false
      health_command = ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:3000/health', timeout=2)\""]
      environment = [
        { name = "PORT", value = "3000" },
        { name = "JWT_EXPIRES_IN", value = "1h" },
        { name = "DB_HOST", value = aws_db_instance.bank.address },
        { name = "DB_PORT", value = "5432" },
        { name = "DB_USER", value = "bank_app" },
        { name = "DB_NAME", value = var.db_name },
        { name = "GOOGLE_CLIENT_ID", value = var.google_client_id },
        { name = "GOOGLE_CALLBACK_URL", value = "https://${var.domain_name}/api/auth/google/callback" },
        { name = "PORTAL_BASE_URL", value = "https://${var.domain_name}" },
      ]
      secrets = concat([
        { name = "DB_PASSWORD", valueFrom = var.db_app_password_secret_arn },
        { name = "JWT_SECRET", valueFrom = var.jwt_secret_arn },
      ], var.google_client_secret_arn == "" ? [] : [
        { name = "GOOGLE_CLIENT_SECRET", valueFrom = var.google_client_secret_arn },
      ])
    }
    accounts-api = {
      image = "accounts-api", port = 3000, cpu = 1024, memory = 2048
      desired = 2, min = 2, max = 8, security_group = "app"
      discovery = "accounts-api", attach_alb = false
      health_command = ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:3000/health', timeout=2)\""]
      environment = [
        { name = "PORT", value = "3000" },
        { name = "BILLERS_ACCOUNT_NUMBER", value = "BILLERS-0" },
        { name = "DB_HOST", value = aws_db_instance.bank.address },
        { name = "DB_PORT", value = "5432" },
        { name = "DB_USER", value = "bank_app" },
        { name = "DB_NAME", value = var.db_name },
      ]
      secrets = [
        { name = "DB_PASSWORD", valueFrom = var.db_app_password_secret_arn },
        { name = "JWT_SECRET", valueFrom = var.jwt_secret_arn },
      ]
    }
    payments-service = {
      image = "payments-service", port = 3000, cpu = 512, memory = 1024
      desired = 2, min = 2, max = 6, security_group = "app"
      discovery = "payments-service", attach_alb = false
      health_command = ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:3000/health', timeout=2)\""]
      environment = [
        { name = "PORT", value = "3000" },
        { name = "ACCOUNTS_API_URL", value = "http://${local.discovery_fqdns["accounts-api"]}:3000" },
        { name = "BILLERS_ACCOUNT_NUMBER", value = "BILLERS-0" },
      ]
      secrets = []
    }
  }
  scalable_services = {
    for name, spec in local.service_specs : name => spec
    if spec.max > spec.min
  }
  cloudwatch_service_names = toset(concat(keys(local.service_specs), ["db-migrations"]))
  application_error_services = toset(["auth-service", "accounts-api", "payments-service"])
}

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags = { Name = "${local.prefix}-vpc" }
}
resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "${local.prefix}-igw" }
}
resource "aws_subnet" "public" {
  for_each = local.az_map
  vpc_id                  = aws_vpc.main.id
  availability_zone       = each.key
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, each.value)
  map_public_ip_on_launch = true
  tags = { Name = "${local.prefix}-public-${each.value + 1}", Tier = "public" }
}
resource "aws_subnet" "private" {
  for_each = local.az_map
  vpc_id                  = aws_vpc.main.id
  availability_zone       = each.key
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, each.value + 10)
  map_public_ip_on_launch = false
  tags = { Name = "${local.prefix}-private-${each.value + 1}", Tier = "private" }
}
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }
  tags = { Name = "${local.prefix}-public" }
}
resource "aws_route_table_association" "public" {
  for_each = aws_subnet.public
  subnet_id      = each.value.id
  route_table_id = aws_route_table.public.id
}
resource "aws_eip" "nat" {
  for_each = local.az_map
  domain   = "vpc"
  depends_on = [aws_internet_gateway.main]
  tags = { Name = "${local.prefix}-nat-${each.value + 1}" }
}
resource "aws_nat_gateway" "main" {
  for_each = local.az_map
  allocation_id = aws_eip.nat[each.key].id
  subnet_id     = aws_subnet.public[each.key].id
  depends_on    = [aws_internet_gateway.main]
  tags = { Name = "${local.prefix}-nat-${each.value + 1}" }
}
resource "aws_route_table" "private" {
  for_each = local.az_map
  vpc_id   = aws_vpc.main.id
  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.main[each.key].id
  }
  tags = { Name = "${local.prefix}-private-${each.value + 1}" }
}
resource "aws_route_table_association" "private" {
  for_each = aws_subnet.private
  subnet_id      = each.value.id
  route_table_id = aws_route_table.private[each.key].id
}

resource "aws_security_group" "alb" {
  name        = "${local.prefix}-alb"
  description = "Public HTTPS ingress to managed ALB only"
  vpc_id      = aws_vpc.main.id
  ingress {
    from_port = 80
    to_port   = 80
    protocol  = "tcp"
    cidr_blocks = var.allowed_ingress_cidrs
  }
  ingress {
    from_port = 443
    to_port   = 443
    protocol  = "tcp"
    cidr_blocks = var.allowed_ingress_cidrs
  }
  egress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = { Name = "${local.prefix}-alb" }
}
resource "aws_security_group" "firewall" {
  name        = "${local.prefix}-firewall"
  description = "Firewall tasks accept HTTP only from ALB"
  vpc_id      = aws_vpc.main.id
  ingress {
    from_port = 80
    to_port   = 80
    protocol  = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  egress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = { Name = "${local.prefix}-firewall" }
}
resource "aws_security_group" "gateway" {
  name        = "${local.prefix}-gateway"
  description = "Gateway tasks accept HTTP only from firewall tasks"
  vpc_id      = aws_vpc.main.id
  ingress {
    from_port = 80
    to_port   = 80
    protocol  = "tcp"
    security_groups = [aws_security_group.firewall.id]
  }
  egress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = { Name = "${local.prefix}-gateway" }
}
resource "aws_security_group" "app" {
  name        = "${local.prefix}-app"
  description = "Application containers accept HTTP from gateway and app peers"
  vpc_id      = aws_vpc.main.id
  ingress {
    from_port = 3000
    to_port   = 3000
    protocol  = "tcp"
    security_groups = [aws_security_group.gateway.id]
  }
  ingress {
    from_port = 3000
    to_port   = 3000
    protocol  = "tcp"
    self      = true
  }
  egress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = { Name = "${local.prefix}-app" }
}
resource "aws_security_group" "database" {
  name        = "${local.prefix}-database"
  description = "Private PostgreSQL reachable only from app tasks"
  vpc_id      = aws_vpc.main.id
  ingress {
    from_port = 5432
    to_port   = 5432
    protocol  = "tcp"
    security_groups = [aws_security_group.app.id]
  }
  egress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = { Name = "${local.prefix}-database" }
}

resource "aws_db_subnet_group" "main" {
  name       = "${local.prefix}-db"
  subnet_ids = local.private_subnet_ids
  tags = { Name = "${local.prefix}-db" }
}
resource "aws_db_instance" "bank" {
  identifier                  = "${local.prefix}-postgres"
  engine                      = "postgres"
  engine_version              = var.postgres_engine_version == "" ? null : var.postgres_engine_version
  instance_class              = var.db_instance_class
  allocated_storage           = var.db_allocated_storage
  max_allocated_storage       = var.db_max_allocated_storage
  storage_type                = "gp3"
  storage_encrypted           = true
  db_name                     = var.db_name
  username                    = var.db_master_username
  manage_master_user_password = true
  multi_az                    = true
  db_subnet_group_name        = aws_db_subnet_group.main.name
  vpc_security_group_ids      = [aws_security_group.database.id]
  publicly_accessible         = false
  backup_retention_period     = 14
  auto_minor_version_upgrade = true
  copy_tags_to_snapshot      = true
  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]
  apply_immediately           = false
  deletion_protection         = true
  skip_final_snapshot         = false
  final_snapshot_identifier   = "${local.prefix}-final-snapshot"
  tags = { Name = "${local.prefix}-postgres" }
}

resource "aws_service_discovery_private_dns_namespace" "main" {
  name        = "${local.prefix}.internal"
  description = "Private service discovery for Banco Aurora ECS tasks"
  vpc         = aws_vpc.main.id
}
resource "aws_service_discovery_service" "services" {
  for_each = local.discovery_names
  name     = each.key
  dns_config {
    namespace_id   = aws_service_discovery_private_dns_namespace.main.id
    routing_policy = "MULTIVALUE"
    dns_records {
      ttl  = 10
      type = "A"
    }
  }
}

resource "aws_ecs_cluster" "main" {
  name = "${local.prefix}-cluster"
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
  tags = { Name = "${local.prefix}-cluster" }
}
resource "aws_cloudwatch_log_group" "service" {
  for_each          = local.cloudwatch_service_names
  name              = "/ecs/${local.prefix}/${each.key}"
  retention_in_days = 30
}
resource "aws_iam_role" "execution" {
  name = "${local.prefix}-ecs-execution"
  assume_role_policy = jsonencode({
    Version = "2012-10-17",
    Statement = [{
      Effect = "Allow",
      Principal = { Service = "ecs-tasks.amazonaws.com" },
      Action = "sts:AssumeRole"
    }]
  })
}
resource "aws_iam_role_policy_attachment" "execution_managed" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}
resource "aws_iam_role_policy" "execution_secrets" {
  name = "read-application-secrets"
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [{
      Effect = "Allow",
      Action = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"],
      Resource = concat(
        [
          var.db_app_password_secret_arn,
          var.db_exporter_password_secret_arn,
          var.jwt_secret_arn,
          aws_db_instance.bank.master_user_secret[0].secret_arn
        ],
        var.google_client_secret_arn == "" ? [] : [var.google_client_secret_arn]
      )
    }]
  })
}
resource "aws_iam_role" "task" {
  name = "${local.prefix}-ecs-task"
  assume_role_policy = jsonencode({
    Version = "2012-10-17",
    Statement = [{
      Effect = "Allow",
      Principal = { Service = "ecs-tasks.amazonaws.com" },
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_ecr_repository" "images" {
  for_each = toset(["firewall", "gateway", "frontend", "auth-service", "accounts-api", "payments-service", "db-migrations"])
  name                 = "${local.prefix}/${each.key}"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false
  image_scanning_configuration { scan_on_push = true }
  encryption_configuration { encryption_type = "AES256" }
}
resource "aws_ecr_lifecycle_policy" "images" {
  for_each   = aws_ecr_repository.images
  repository = each.value.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Retain the most recent 20 images"
      selection = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 20 }
      action = { type = "expire" }
    }]
  })
}

resource "aws_s3_bucket" "alb_logs" {
  bucket        = "${local.prefix}-${data.aws_caller_identity.current.account_id}-${var.aws_region}-alb-logs"
  force_destroy = false
  tags = { Name = "${local.prefix}-alb-access-logs" }
}
resource "aws_s3_bucket_public_access_block" "alb_logs" {
  bucket                  = aws_s3_bucket.alb_logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_server_side_encryption_configuration" "alb_logs" {
  bucket = aws_s3_bucket.alb_logs.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}
resource "aws_s3_bucket_versioning" "alb_logs" {
  bucket = aws_s3_bucket.alb_logs.id
  versioning_configuration { status = "Enabled" }
}
resource "aws_s3_bucket_lifecycle_configuration" "alb_logs" {
  bucket = aws_s3_bucket.alb_logs.id
  rule {
    id     = "expire-old-access-logs"
    status = "Enabled"
    filter { prefix = "${local.prefix}/" }
    expiration { days = 90 }
    noncurrent_version_expiration { noncurrent_days = 30 }
  }
}
resource "aws_s3_bucket_policy" "alb_logs" {
  bucket = aws_s3_bucket.alb_logs.id
  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Sid = "AllowELBLogDeliveryAclCheck", Effect = "Allow",
        Principal = { Service = "logdelivery.elasticloadbalancing.amazonaws.com" },
        Action = "s3:GetBucketAcl",
        Resource = aws_s3_bucket.alb_logs.arn
      },
      {
        Sid = "AllowELBLogDeliveryWrite", Effect = "Allow",
        Principal = { Service = "logdelivery.elasticloadbalancing.amazonaws.com" },
        Action = "s3:PutObject",
        Resource = "${aws_s3_bucket.alb_logs.arn}/${local.prefix}/AWSLogs/${data.aws_caller_identity.current.account_id}/*",
        Condition = { StringEquals = { "s3:x-amz-acl" = "bucket-owner-full-control" } }
      }
    ]
  })
}

resource "aws_lb" "main" {
  name                       = substr("${local.prefix}-public-alb", 0, 32)
  internal                   = false
  load_balancer_type         = "application"
  security_groups            = [aws_security_group.alb.id]
  subnets                    = local.public_subnet_ids
  enable_deletion_protection = true
  enable_cross_zone_load_balancing = true
  access_logs {
    bucket  = aws_s3_bucket.alb_logs.id
    prefix  = local.prefix
    enabled = true
  }
  depends_on = [aws_s3_bucket_policy.alb_logs]
  tags = { Name = "${local.prefix}-public-alb" }
}
resource "aws_lb_target_group" "firewall" {
  name                 = substr("${local.prefix}-firewall", 0, 32)
  port                 = 80
  protocol             = "HTTP"
  vpc_id               = aws_vpc.main.id
  target_type          = "ip"
  deregistration_delay = 30
  health_check {
    enabled             = true
    path                = "/firewall-health"
    matcher             = "200"
    interval            = 15
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }
  tags = { Name = "${local.prefix}-firewall" }
}
resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"
  default_action {
    type = "redirect"
    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
}
resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.main.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = var.certificate_arn
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.firewall.arn
  }
}
resource "aws_wafv2_web_acl" "main" {
  count       = var.enable_waf ? 1 : 0
  name        = "${local.prefix}-web-acl"
  description = "Managed common protections plus per-IP rate limiting"
  scope       = "REGIONAL"
  default_action {
    allow {}
  }
  rule {
    name     = "AWSManagedCommonRuleSet"
    priority = 10
    override_action {
      none {}
    }
    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesCommonRuleSet"
        vendor_name = "AWS"
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.prefix}-common-rules"
      sampled_requests_enabled   = true
    }
  }
  rule {
    name     = "RateLimitByIp"
    priority = 20
    action {
      block {}
    }
    statement {
      rate_based_statement {
        limit              = var.waf_rate_limit_per_5m
        aggregate_key_type = "IP"
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.prefix}-rate-limit"
      sampled_requests_enabled   = true
    }
  }
  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = "${local.prefix}-web-acl"
    sampled_requests_enabled   = true
  }
  tags = { Name = "${local.prefix}-web-acl" }
}
resource "aws_wafv2_web_acl_association" "alb" {
  count        = var.enable_waf ? 1 : 0
  resource_arn = aws_lb.main.arn
  web_acl_arn  = aws_wafv2_web_acl.main[0].arn
}
resource "aws_route53_record" "application" {
  count      = var.route53_zone_id == "" || !var.enable_application ? 0 : 1
  depends_on = [aws_ecs_service.app]
  zone_id    = var.route53_zone_id
  name    = var.domain_name
  type    = "A"
  alias {
    name                   = aws_lb.main.dns_name
    zone_id                = aws_lb.main.zone_id
    evaluate_target_health = true
  }
}

resource "aws_ecs_task_definition" "service" {
  for_each                 = local.service_specs
  family                   = "${local.prefix}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = tostring(each.value.cpu)
  memory                   = tostring(each.value.memory)
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }
  container_definitions = jsonencode([{
    name      = each.key
    image     = "${aws_ecr_repository.images[each.value.image].repository_url}:${var.image_tag}"
    essential = true
    cpu       = each.value.cpu
    memory    = each.value.memory
    portMappings = [{
      containerPort = each.value.port
      hostPort      = each.value.port
      protocol      = "tcp"
    }]
    environment = each.value.environment
    secrets     = each.value.secrets
    healthCheck = {
      command     = each.value.health_command
      interval    = 30
      timeout     = 5
      retries     = 3
      startPeriod = 60
    }
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.service[each.key].name
        "awslogs-region"        = var.aws_region
        "awslogs-stream-prefix" = each.key
        "mode"                  = "non-blocking"
        "max-buffer-size"       = "25m"
      }
    }
  }])
  tags = { Name = "${local.prefix}-${each.key}" }
}

resource "aws_ecs_task_definition" "db_migrations" {
  family                   = "${local.prefix}-db-migrations"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "256"
  memory                   = "512"
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  container_definitions = jsonencode([{
    name       = "db-migrations"
    image      = "${aws_ecr_repository.images["db-migrations"].repository_url}:${var.image_tag}"
    essential  = true
    entryPoint = ["/bin/sh", "-ec"]
    command    = ["for file in /migrations/*.sql; do echo \"Applying $file\"; psql -X -v ON_ERROR_STOP=1 -f \"$file\"; done"]
    environment = [
      { name = "PGHOST", value = aws_db_instance.bank.address },
      { name = "PGPORT", value = "5432" },
      { name = "PGUSER", value = var.db_master_username },
      { name = "PGDATABASE", value = var.db_name },
      { name = "POSTGRES_USER", value = var.db_master_username },
      { name = "POSTGRES_DB", value = var.db_name },
    ]
    secrets = [
      { name = "PGPASSWORD", valueFrom = "${aws_db_instance.bank.master_user_secret[0].secret_arn}:password::" },
      { name = "DB_APP_PASSWORD", valueFrom = var.db_app_password_secret_arn },
      { name = "DB_EXPORTER_PASSWORD", valueFrom = var.db_exporter_password_secret_arn },
    ]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.service["db-migrations"].name
        "awslogs-region"        = var.aws_region
        "awslogs-stream-prefix" = "db-migrations"
        "mode"                  = "non-blocking"
        "max-buffer-size"       = "10m"
      }
    }
  }])
  tags = { Name = "${local.prefix}-db-migrations" }
}

resource "aws_ecs_service" "app" {
  # Do not expose application tasks until the schema bootstrap has succeeded.
  for_each = var.enable_application ? local.service_specs : {}
  name                               = "${local.prefix}-${each.key}"
  cluster                            = aws_ecs_cluster.main.id
  task_definition                    = aws_ecs_task_definition.service[each.key].arn
  desired_count                      = each.value.desired
  launch_type                        = "FARGATE"
  platform_version                   = "LATEST"
  enable_execute_command             = false
  enable_ecs_managed_tags            = true
  availability_zone_rebalancing      = "ENABLED"
  health_check_grace_period_seconds  = each.value.attach_alb ? 90 : null
  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200
  # Terraform waits for healthy tasks before later publishing DNS.
  wait_for_steady_state              = true
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  network_configuration {
    subnets          = local.private_subnet_ids
    security_groups  = [each.value.security_group == "firewall" ? aws_security_group.firewall.id : each.value.security_group == "gateway" ? aws_security_group.gateway.id : aws_security_group.app.id]
    assign_public_ip = false
  }
  dynamic "load_balancer" {
    for_each = each.value.attach_alb ? [true] : []
    content {
      target_group_arn = aws_lb_target_group.firewall.arn
      container_name   = each.key
      container_port   = each.value.port
    }
  }
  dynamic "service_registries" {
    for_each = each.value.discovery == null ? [] : [each.value.discovery]
    content {
      registry_arn = aws_service_discovery_service.services[service_registries.value].arn
    }
  }
  lifecycle {
    ignore_changes = [desired_count]
  }
  depends_on = [
    aws_iam_role_policy.execution_secrets,
    aws_iam_role_policy_attachment.execution_managed
  ]
  tags = { Name = "${local.prefix}-${each.key}" }
}

resource "aws_appautoscaling_target" "ecs" {
  for_each = var.enable_application ? local.scalable_services : {}
  max_capacity       = each.value.max
  min_capacity       = each.value.min
  resource_id        = "service/${aws_ecs_cluster.main.name}/${aws_ecs_service.app[each.key].name}"
  scalable_dimension = "ecs:service:DesiredCount"
  service_namespace  = "ecs"
}
resource "aws_appautoscaling_policy" "cpu" {
  for_each = var.enable_application ? local.scalable_services : {}
  name               = "${local.prefix}-${each.key}-cpu"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.ecs[each.key].resource_id
  scalable_dimension = aws_appautoscaling_target.ecs[each.key].scalable_dimension
  service_namespace  = aws_appautoscaling_target.ecs[each.key].service_namespace
  target_tracking_scaling_policy_configuration {
    target_value       = 60
    scale_in_cooldown  = 300
    scale_out_cooldown = 60
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
  }
}
resource "aws_appautoscaling_policy" "firewall_requests" {
  for_each           = var.enable_application ? { firewall = local.scalable_services["firewall"] } : {}
  name               = "${local.prefix}-${each.key}-alb-requests"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.ecs[each.key].resource_id
  scalable_dimension = aws_appautoscaling_target.ecs[each.key].scalable_dimension
  service_namespace  = aws_appautoscaling_target.ecs[each.key].service_namespace
  target_tracking_scaling_policy_configuration {
    target_value       = 1000
    scale_in_cooldown  = 300
    scale_out_cooldown = 60
    predefined_metric_specification {
      predefined_metric_type = "ALBRequestCountPerTarget"
      resource_label         = "${aws_lb.main.arn_suffix}/${aws_lb_target_group.firewall.arn_suffix}"
    }
  }
}

resource "aws_sns_topic" "alerts" {
  name = "${local.prefix}-alerts"
}
resource "aws_sns_topic_subscription" "email" {
  count     = var.alert_email == "" ? 0 : 1
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}
resource "aws_cloudwatch_metric_alarm" "ecs_cpu" {
  for_each = var.enable_application ? local.scalable_services : {}
  alarm_name          = "${local.prefix}-${each.key}-cpu-high"
  alarm_description   = "CPU alta sustentada; ECS Service Auto Scaling tambem observa esta metrica."
  namespace           = "AWS/ECS"
  metric_name         = "CPUUtilization"
  statistic           = "Average"
  period              = 60
  evaluation_periods  = 3
  threshold           = 80
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  dimensions = {
    ClusterName = aws_ecs_cluster.main.name
    ServiceName = aws_ecs_service.app[each.key].name
  }
  alarm_actions = [aws_sns_topic.alerts.arn]
  ok_actions    = [aws_sns_topic.alerts.arn]
}
resource "aws_cloudwatch_metric_alarm" "alb_target_5xx" {
  alarm_name          = "${local.prefix}-alb-target-5xx"
  alarm_description   = "Erro HTTP 5xx nas tasks de firewall/upstream acima do limite."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HTTPCode_Target_5XX_Count"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 2
  threshold           = 5
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  dimensions = {
    LoadBalancer = aws_lb.main.arn_suffix
    TargetGroup  = aws_lb_target_group.firewall.arn_suffix
  }
  alarm_actions = [aws_sns_topic.alerts.arn]
  ok_actions    = [aws_sns_topic.alerts.arn]
}
resource "aws_cloudwatch_metric_alarm" "alb_no_healthy_targets" {
  count               = var.enable_application ? 1 : 0
  alarm_name          = "${local.prefix}-alb-no-healthy-firewall-targets"
  alarm_description   = "Nenhuma task de firewall saudavel; verificar ECS, health checks e deploy."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HealthyHostCount"
  statistic           = "Minimum"
  period              = 60
  evaluation_periods  = 2
  threshold           = 1
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "breaching"
  dimensions = {
    LoadBalancer = aws_lb.main.arn_suffix
    TargetGroup  = aws_lb_target_group.firewall.arn_suffix
  }
  alarm_actions = [aws_sns_topic.alerts.arn]
  ok_actions    = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "alb_elb_5xx" {
  alarm_name          = "${local.prefix}-alb-generated-5xx"
  alarm_description   = "Erros 5xx gerados pelo ALB; revisar saturacao/health de targets/limites de conexao."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HTTPCode_ELB_5XX_Count"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 2
  threshold           = 5
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  dimensions = {
    LoadBalancer = aws_lb.main.arn_suffix
  }
  alarm_actions = [aws_sns_topic.alerts.arn]
  ok_actions    = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "rds_free_storage_low" {
  alarm_name          = "${local.prefix}-rds-free-storage-low"
  alarm_description   = "Storage livre do PostgreSQL abaixo de 5 GiB; verificar autogrowth/capacidade."
  namespace           = "AWS/RDS"
  metric_name         = "FreeStorageSpace"
  statistic           = "Minimum"
  period              = 300
  evaluation_periods  = 2
  threshold           = 5368709120
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "notBreaching"
  dimensions          = { DBInstanceIdentifier = aws_db_instance.bank.id }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}
resource "aws_cloudwatch_metric_alarm" "rds_cpu" {
  alarm_name          = "${local.prefix}-rds-cpu-high"
  alarm_description   = "CPU RDS alta; revise carga, tamanho da instancia e queries."
  namespace           = "AWS/RDS"
  metric_name         = "CPUUtilization"
  statistic           = "Average"
  period              = 300
  evaluation_periods  = 2
  threshold           = 80
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  dimensions = { DBInstanceIdentifier = aws_db_instance.bank.id }
  alarm_actions = [aws_sns_topic.alerts.arn]
  ok_actions    = [aws_sns_topic.alerts.arn]
}
resource "aws_cloudwatch_metric_alarm" "rds_connections" {
  alarm_name          = "${local.prefix}-rds-connections-high"
  alarm_description   = "Numero de conexoes PostgreSQL aproximando-se do limite operacional."
  namespace           = "AWS/RDS"
  metric_name         = "DatabaseConnections"
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 2
  threshold           = 150
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  dimensions = { DBInstanceIdentifier = aws_db_instance.bank.id }
  alarm_actions = [aws_sns_topic.alerts.arn]
  ok_actions    = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_log_metric_filter" "app_errors" {
  for_each       = local.application_error_services
  name           = "${local.prefix}-${each.key}-application-errors"
  log_group_name = aws_cloudwatch_log_group.service[each.key].name
  pattern        = "{ $.level = \"error\" || $.level = \"fatal\" }"
  metric_transformation {
    name       = "ApplicationErrors"
    namespace  = "${local.prefix}/Application"
    value      = "1"
    dimensions = { service = each.key }
  }
}

resource "aws_cloudwatch_metric_alarm" "app_errors" {
  for_each            = local.application_error_services
  alarm_name          = "${local.prefix}-${each.key}-application-errors"
  alarm_description   = "Mais de 5 eventos de erro/fatal em cinco minutos para o servico."
  namespace           = "${local.prefix}/Application"
  metric_name         = "ApplicationErrors"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 5
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  dimensions          = { service = each.key }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_log_metric_filter" "login_failures" {
  name           = "${local.prefix}-login-failures"
  log_group_name = aws_cloudwatch_log_group.service["auth-service"].name
  pattern        = "{ $.event = \"login_attempt\" && $.result = \"failure\" }"
  metric_transformation {
    name           = "LoginFailures"
    namespace      = "${local.prefix}/Security"
    value          = "1"
    default_value  = 0
  }
}

resource "aws_cloudwatch_metric_alarm" "login_failures" {
  alarm_name          = "${local.prefix}-login-failures-spike"
  alarm_description   = "Mais de 15 tentativas de login malsucedidas em cinco minutos."
  namespace           = "${local.prefix}/Security"
  metric_name         = "LoginFailures"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 15
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_log_metric_filter" "transfer_failures" {
  name           = "${local.prefix}-transfer-failures"
  log_group_name = aws_cloudwatch_log_group.service["accounts-api"].name
  pattern        = "{ $.event = \"transfer_attempt\" && $.result = \"failed\" }"
  metric_transformation {
    name          = "TransferFailures"
    namespace     = "${local.prefix}/Business"
    value         = "1"
    default_value = 0
  }
}

resource "aws_cloudwatch_metric_alarm" "transfer_failures" {
  alarm_name          = "${local.prefix}-transfer-failures-spike"
  alarm_description   = "Mais de 20 transferencias recusadas/falhas em cinco minutos; investigar causa antes de classificar como incidente."
  namespace           = "${local.prefix}/Business"
  metric_name         = "TransferFailures"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 20
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_log_group" "vpc_flow" {
  name              = "/aws/vpc/${local.prefix}/flow-logs"
  retention_in_days = 30
}
resource "aws_iam_role" "vpc_flow" {
  name = "${local.prefix}-vpc-flow-logs"
  assume_role_policy = jsonencode({
    Version = "2012-10-17",
    Statement = [{
      Effect = "Allow",
      Principal = { Service = "vpc-flow-logs.amazonaws.com" },
      Action = "sts:AssumeRole"
    }]
  })
}
resource "aws_iam_role_policy" "vpc_flow" {
  name = "write-flow-logs"
  role = aws_iam_role.vpc_flow.id
  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [{
      Effect = "Allow",
      Action = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents", "logs:DescribeLogGroups", "logs:DescribeLogStreams"],
      Resource = "*"
    }]
  })
}
resource "aws_flow_log" "main" {
  vpc_id               = aws_vpc.main.id
  traffic_type         = "ALL"
  log_destination_type = "cloud-watch-logs"
  log_destination      = aws_cloudwatch_log_group.vpc_flow.arn
  iam_role_arn         = aws_iam_role.vpc_flow.arn
  depends_on           = [aws_iam_role_policy.vpc_flow]
  tags = { Name = "${local.prefix}-vpc-flow-logs" }
}
