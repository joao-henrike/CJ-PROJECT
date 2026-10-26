#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MODULE_DIR="$ROOT_DIR/infra/aws-ha"
cd "$MODULE_DIR"
for cmd in aws docker terraform jq git; do command -v "$cmd" >/dev/null || { echo "$cmd is required" >&2; exit 1; }; done
TAG="${IMAGE_TAG:-$(git -C "$ROOT_DIR" rev-parse --short HEAD)}"
REGION="$(terraform output -raw aws_region)"
REPOSITORIES="$(terraform output -json ecr_repository_urls)"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com"

push_image() {
  local name="$1" context="$2" dockerfile="$3" uri
  uri="$(printf "%s" "$REPOSITORIES" | jq -er --arg name "$name" ".[$name]")"
  echo "Building and publishing $name:$TAG"
  docker build --pull -f "$ROOT_DIR/$dockerfile" -t "$uri:$TAG" "$ROOT_DIR/$context"
  docker push "$uri:$TAG"
}
push_image firewall apps/firewall apps/firewall/Dockerfile
push_image gateway apps/gateway apps/gateway/Dockerfile
push_image frontend apps/frontend apps/frontend/Dockerfile
push_image auth-service apps/backend apps/backend/auth-service/Dockerfile
push_image accounts-api apps/backend apps/backend/accounts-api/Dockerfile
push_image payments-service apps/backend apps/backend/payments-service/Dockerfile
push_image db-migrations . infra/aws-ha/db-migrations/Dockerfile
echo "Images published with tag: $TAG"
echo "Run terraform apply -var=image_tag=$TAG after reviewing terraform plan."
