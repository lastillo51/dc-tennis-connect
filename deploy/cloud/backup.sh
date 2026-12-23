#!/usr/bin/env bash

set -euo pipefail
umask 077

DEPLOY_DIR="/opt/dc-tennis-connect"

cd "$DEPLOY_DIR"

BUCKET="$(cat backup-bucket.txt)"

[[ "$BUCKET" =~ ^dc-tennis-connect-backups-[0-9]{12}-us-east-1$ ]]

COMPOSE=(
    docker compose
    --env-file cloud.env
    -f compose.cloud.yaml
)

DATABASE="$(
    "${COMPOSE[@]}" exec -T db \
        psql -X -w -At \
        -U dc_tennis \
        -d dc_tennis_cloud \
        -c 'SELECT current_database()'
)"

test "$DATABASE" = "dc_tennis_cloud"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_NAME="dc-tennis-cloud-${STAMP}-$$.dump"

WORK_DIR="$(mktemp -d)"

trap 'rm -rf -- "$WORK_DIR"' EXIT

BACKUP_FILE="$WORK_DIR/$BACKUP_NAME"

"${COMPOSE[@]}" exec -T db \
    pg_dump \
        -U dc_tennis \
        -d dc_tennis_cloud \
        --format=custom \
        --no-owner \
        --no-acl \
    > "$BACKUP_FILE"

test -s "$BACKUP_FILE"

"${COMPOSE[@]}" exec -T db \
    pg_restore --list \
    < "$BACKUP_FILE" \
    > /dev/null

(
    cd "$WORK_DIR"
    sha256sum "$BACKUP_NAME" > "$BACKUP_NAME.sha256"
)

PREFIX="postgresql/backups"

aws s3 cp \
    "$BACKUP_FILE" \
    "s3://$BUCKET/$PREFIX/$BACKUP_NAME" \
    --sse AES256 \
    --only-show-errors

aws s3 cp \
    "$BACKUP_FILE.sha256" \
    "s3://$BUCKET/$PREFIX/$BACKUP_NAME.sha256" \
    --sse AES256 \
    --only-show-errors

printf '%s\n' \
    "$PREFIX/$BACKUP_NAME" \
    > "$DEPLOY_DIR/latest-backup-key.txt"

echo "PASS: PostgreSQL backup uploaded and archive validated"