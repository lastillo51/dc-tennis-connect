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

"${COMPOSE[@]}" config --quiet

# Retrieve the non-secret image reference without printing
# the environment file or sourcing it as executable code.
APP_IMAGE="$(
    sed -n 's/^APP_IMAGE=//p' "$DEPLOY_DIR/cloud.env"
)"

REGISTRY="${APP_IMAGE%%/*}"

aws ecr get-login-password --region us-east-1 \
    | docker login \
        --username AWS \
        --password-stdin "$REGISTRY"

# Remove the temporary registry login after deployment.
trap 'docker logout "$REGISTRY" >/dev/null 2>&1 || true' EXIT

"${COMPOSE[@]}" pull db api

"${COMPOSE[@]}" up -d --wait --wait-timeout 180 db

# Apply migrations before starting the application.
"${COMPOSE[@]}" run --rm --no-deps migrate

"${COMPOSE[@]}" up -d --wait --wait-timeout 180 api

"${COMPOSE[@]}" ps

curl --fail --silent --show-error \
    http://127.0.0.1:8000/health

printf '\nPASS: Cloud application deployed\n'