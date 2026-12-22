#!/usr/bin/env bash

set -euo pipefail
umask 077

DEPLOY_DIR="/opt/dc-tennis-connect"
REGION="us-east-1"
PARAMETER="/dc-tennis-connect/cloud/db-password"

APP_IMAGE="${1:?Supply the application image digest}"
POSTGRES_IMAGE="${2:?Supply the PostgreSQL image digest}"
CADDY_IMAGE="${3:?Supply the Caddy image digest}"
APP_ORIGIN="${4:-https://localhost:18443}"

if [[ ! "$APP_IMAGE" =~ ^[0-9]{12}\.dkr\.ecr\.us-east-1\.amazonaws\.com/dc-tennis-connect@sha256:[a-f0-9]{64}$ ]]; then
    echo "FAIL: Expected a project ECR image digest"
    exit 1
fi

if [[ ! "$POSTGRES_IMAGE" =~ ^(docker\.io/library/)?postgres@sha256:[a-f0-9]{64}$ ]]; then
    echo "FAIL: Expected a PostgreSQL image digest"
    exit 1
fi

if [[ ! "$CADDY_IMAGE" =~ ^(docker\.io/library/)?caddy@sha256:[a-f0-9]{64}$ ]]; then
    echo "FAIL: Expected a Caddy image digest"
    exit 1
fi

if [[ "$APP_ORIGIN" != "https://localhost:18443" ]]; then
    echo "FAIL: Unexpected application origin"
    exit 1
fi

DB_PASSWORD="$(
    aws ssm get-parameter \
        --region "$REGION" \
        --name "$PARAMETER" \
        --with-decryption \
        --query Parameter.Value \
        --output text
)"

if [[ ! "$DB_PASSWORD" =~ ^[a-f0-9]{64}$ ]]; then
    echo "FAIL: Unexpected database password format"
    exit 1
fi

install -d -m 700 "$DEPLOY_DIR"

TEMP_FILE="$(mktemp "$DEPLOY_DIR/.cloud.env.XXXXXX")"

trap 'rm -f "$TEMP_FILE"' EXIT

{
    printf 'APP_IMAGE=%s\n' "$APP_IMAGE"
    printf 'POSTGRES_IMAGE=%s\n' "$POSTGRES_IMAGE"
    printf 'CADDY_IMAGE=%s\n' "$CADDY_IMAGE"
    printf 'DB_PASSWORD=%s\n' "$DB_PASSWORD"
    printf 'AUTH_APPLICATION_ORIGIN=%s\n' "$APP_ORIGIN"
} > "$TEMP_FILE"

chmod 600 "$TEMP_FILE"
mv "$TEMP_FILE" "$DEPLOY_DIR/cloud.env"

unset DB_PASSWORD

echo "PASS: Protected HTTPS cloud environment configured"