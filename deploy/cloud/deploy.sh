#!/usr/bin/env bash

set -euo pipefail
umask 077

DEPLOY_DIR="/opt/dc-tennis-connect"

cd "$DEPLOY_DIR"

COMPOSE=(
    docker compose
    --env-file "$DEPLOY_DIR/cloud.env"
    -f "$DEPLOY_DIR/compose.cloud.yaml"
)

test -s "$DEPLOY_DIR/cloud.env"
test -s "$DEPLOY_DIR/Caddyfile"

"${COMPOSE[@]}" config --quiet

APP_IMAGE="$(
    sed -n 's/^APP_IMAGE=//p' "$DEPLOY_DIR/cloud.env"
)"

REGISTRY="${APP_IMAGE%%/*}"

aws ecr get-login-password --region us-east-1 \
    | docker login \
        --username AWS \
        --password-stdin "$REGISTRY"

trap 'docker logout "$REGISTRY" >/dev/null 2>&1 || true' EXIT

"${COMPOSE[@]}" pull db api proxy

# Stop application traffic before database migrations.
"${COMPOSE[@]}" stop proxy api

"${COMPOSE[@]}" up -d --wait --wait-timeout 180 db

"${COMPOSE[@]}" run --rm --no-deps migrate

"${COMPOSE[@]}" up -d --wait --wait-timeout 180 api

"${COMPOSE[@]}" up -d proxy

# Verify the application from inside its container.
"${COMPOSE[@]}" exec -T api python -c \
    "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5).read().decode())"

"${COMPOSE[@]}" ps

echo "PASS: Application and reverse proxy deployed"
echo "Trusted HTTPS verification remains required"