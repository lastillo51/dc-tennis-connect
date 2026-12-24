#!/usr/bin/env bash

set -euo pipefail
umask 077

cd /opt/dc-tennis-connect

SOURCE_DB="dc_tennis_cloud"
RESTORE_DB="dc_tennis_restore_verify"
EXPECTED_REVISION="97e9fa1b8428"

BUCKET="$(cat backup-bucket.txt)"
KEY="$(cat latest-backup-key.txt)"

[[ "$BUCKET" =~ ^dc-tennis-connect-backups-[0-9]{12}-us-east-1$ ]]
[[ "$KEY" =~ ^postgresql/backups/dc-tennis-cloud-[0-9TZ-]+\.dump$ ]]

test "$SOURCE_DB" != "$RESTORE_DB"

COMPOSE=(
    docker compose
    --env-file cloud.env
    -f compose.cloud.yaml
)

WORK_DIR="$(mktemp -d)"
CREATED=0

cleanup() {
    local result=$?

    trap - EXIT

    if [[ "$CREATED" == 1 ]]; then
        if ! "${COMPOSE[@]}" exec -T db \
            dropdb \
                -U dc_tennis \
                --if-exists \
                "$RESTORE_DB"
        then
            echo "FAIL: Temporary database cleanup failed"
            result=1
        fi
    fi

    rm -rf -- "$WORK_DIR"

    exit "$result"
}

trap cleanup EXIT

query() {
    local database="$1"
    local sql="$2"

    "${COMPOSE[@]}" exec -T db \
        psql \
            -X -w -At \
            -v ON_ERROR_STOP=1 \
            -U dc_tennis \
            -d "$database" \
            -c "$sql"
}

echo "Verifying source database"

test "$(query "$SOURCE_DB" \
    'SELECT current_database()')" = "$SOURCE_DB"

test "$(query "$SOURCE_DB" \
    'SELECT version_num FROM alembic_version')" \
    = "$EXPECTED_REVISION"

echo "PASS: Source database and migration verified"

EXISTS="$(
    query postgres \
        "SELECT count(*) FROM pg_database
         WHERE datname = '$RESTORE_DB'"
)"

if [[ "$EXISTS" != 0 ]]; then
    echo "FAIL: Restoration database already exists"
    exit 1
fi

NAME="$(basename "$KEY")"

echo "Downloading backup and checksum"

aws s3 cp \
    "s3://$BUCKET/$KEY" \
    "$WORK_DIR/$NAME" \
    --only-show-errors

aws s3 cp \
    "s3://$BUCKET/$KEY.sha256" \
    "$WORK_DIR/$NAME.sha256" \
    --only-show-errors

(
    cd "$WORK_DIR"
    sha256sum -c "$NAME.sha256"
)

echo "PASS: Backup checksum verified"

"${COMPOSE[@]}" exec -T db \
    pg_restore --list \
    < "$WORK_DIR/$NAME" \
    > "$WORK_DIR/archive-inventory.txt"

test -s "$WORK_DIR/archive-inventory.txt"

echo "PASS: PostgreSQL archive readable"

"${COMPOSE[@]}" exec -T db \
    createdb \
        -U dc_tennis \
        "$RESTORE_DB"

CREATED=1

echo "PASS: Isolated restoration database created"

"${COMPOSE[@]}" exec -T db \
    pg_restore \
        -U dc_tennis \
        -d "$RESTORE_DB" \
        --exit-on-error \
        --single-transaction \
        --no-owner \
        --no-acl \
    < "$WORK_DIR/$NAME"

echo "PASS: PostgreSQL archive restored"

RESTORED_REVISION="$(
    query "$RESTORE_DB" \
        'SELECT version_num FROM alembic_version'
)"

test "$RESTORED_REVISION" = "$EXPECTED_REVISION"

echo "PASS: Restored revision $RESTORED_REVISION"

TABLE_SQL="
SELECT tablename
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY tablename;
"

query "$SOURCE_DB" "$TABLE_SQL" \
    > "$WORK_DIR/source-tables.txt"

query "$RESTORE_DB" "$TABLE_SQL" \
    > "$WORK_DIR/restored-tables.txt"

test -s "$WORK_DIR/source-tables.txt"

diff -u \
    "$WORK_DIR/source-tables.txt" \
    "$WORK_DIR/restored-tables.txt"

echo "PASS: Public table inventories match"

VERIFIED=0

while IFS= read -r TABLE
do
    [[ "$TABLE" =~ ^[a-zA-Z_][a-zA-Z0-9_]*$ ]]

    SOURCE_COUNT="$(
        query "$SOURCE_DB" \
            "SELECT count(*) FROM public.\"$TABLE\""
    )"

    RESTORED_COUNT="$(
        query "$RESTORE_DB" \
            "SELECT count(*) FROM public.\"$TABLE\""
    )"

    if [[ "$SOURCE_COUNT" != "$RESTORED_COUNT" ]]; then
        echo "FAIL: Record count mismatch: $TABLE"
        echo "Source: $SOURCE_COUNT"
        echo "Restored: $RESTORED_COUNT"
        exit 1
    fi

    echo "PASS: $TABLE ($RESTORED_COUNT records)"

    VERIFIED=$((VERIFIED + 1))

done < "$WORK_DIR/source-tables.txt"

test "$(query "$RESTORE_DB" \
    'SELECT count(*) FROM courts')" = 3

test "$(query "$RESTORE_DB" \
    'SELECT count(*) FROM court_units')" = 16

echo "PASS: Approved court dataset preserved"

"${COMPOSE[@]}" exec -T db \
    dropdb \
        -U dc_tennis \
        "$RESTORE_DB"

CREATED=0

test "$(query postgres \
    "SELECT count(*) FROM pg_database
     WHERE datname = '$RESTORE_DB'")" = 0

echo "PASS: Temporary restoration database removed"

test "$(query "$SOURCE_DB" \
    'SELECT version_num FROM alembic_version')" \
    = "$EXPECTED_REVISION"

echo "PASS: Original database remains available"
echo "PASS: $VERIFIED public tables verified"
echo "PASS: PostgreSQL restoration verification completed"