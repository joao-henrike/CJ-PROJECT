#!/usr/bin/env bash
set -euo pipefail

MODULE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$MODULE_DIR"
for cmd in aws terraform jq; do command -v "$cmd" >/dev/null || { echo "$cmd is required" >&2; exit 1; }; done
CLUSTER="$(terraform output -raw ecs_cluster_name)"
TASK_DEF="$(terraform output -raw db_migration_task_definition_arn)"
SUBNETS="$(terraform output -json private_subnet_ids | jq -r "join(",")")"
SECURITY_GROUP="$(terraform output -raw migration_security_group_id)"
echo "Starting one-off RDS migration task in private subnets..."
TASK_ARN="$(aws ecs run-task --cluster "$CLUSTER" --launch-type FARGATE --platform-version LATEST --task-definition "$TASK_DEF" --network-configuration "awsvpcConfiguration={subnets=[$SUBNETS],securityGroups=[$SECURITY_GROUP],assignPublicIp=DISABLED}" --query "tasks[0].taskArn" --output text)"
if [[ -z "$TASK_ARN" || "$TASK_ARN" == "None" ]]; then echo "Failed to start migration task; inspect ECS run-task failures." >&2; exit 1; fi
aws ecs wait tasks-stopped --cluster "$CLUSTER" --tasks "$TASK_ARN"
EXIT_CODE="$(aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$TASK_ARN" --query "tasks[0].containers[0].exitCode" --output text)"
aws logs tail "/ecs/$(terraform output -raw name_prefix)/db-migrations" --since 30m || true
if [[ "$EXIT_CODE" != "0" ]]; then echo "Database bootstrap failed (container exit code: $EXIT_CODE)." >&2; exit 1; fi
echo "Database bootstrap/migrations completed successfully."
