#!/usr/bin/env bash

set -euo pipefail
umask 077

DEPLOY_DIR="/opt/dc-tennis-connect"
EXPECTED_REVISION="97e9fa1b8428"

cd "$DEPLOY_DIR"

DIGEST="${1:?Supply the image digest}"

[[ "$DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]]

exec 9>"$DEPLOY_DIR/release.lock"

flock -n 9 || {
    echo "FAIL: Another release is running"
    exit 1
}

CURRENT_IMAGE="$(sed -n 's/^APP_IMAGE=//p' cloud.env)"
REPOSITORY="${CURRENT_IMAGE%@*}"
REGISTRY="${REPOSITORY%%/*}"

[[ "$REPOSITORY" =~ ^[0-9]{12}\.dkr\.ecr\.us-east-1\.amazonaws\.com/dc-tennis-connect$ ]]

NEW_IMAGE="$REPOSITORY@$DIGEST"

COMPOSE=(
    docker compose
    --env-file cloud.env
    -f compose.cloud.yaml
)

verify_health() {
    "${COMPOSE[@]}" up -d \
        --wait --wait-timeout 180 api proxy || return 1

    "${COMPOSE[@]}" exec -T proxy \
        cat /data/caddy/pki/authorities/local/root.crt \
        > "$WORK_DIR/ca.crt" || return 1

    for attempt in $(seq 1 20); do
        if curl -fsS \
            --cacert "$WORK_DIR/ca.crt" \
            https://localhost:8443/health \
            > /dev/null; then
            return 0
        fi

        sleep 3
    done

    return 1
}

WORK_DIR="$(mktemp -d)"

cleanup() {
    docker logout "$REGISTRY" >/dev/null 2>&1 || true
    rm -rf -- "$WORK_DIR"
}

trap cleanup EXIT

aws ecr get-login-password --region us-east-1 \
    | docker login \
        --username AWS \
        --password-stdin "$REGISTRY"

docker pull "$NEW_IMAGE"

IMAGE_REVISION="$(
    docker run --rm "$NEW_IMAGE" \
        python -m alembic heads
)"

test "$IMAGE_REVISION" = "$EXPECTED_REVISION (head)"

DATABASE_REVISION="$(
    "${COMPOSE[@]}" exec -T db \
        psql -X -w -At \
        -U dc_tennis \
        -d dc_tennis_cloud \
        -c 'SELECT version_num FROM alembic_version'
)"

test "$DATABASE_REVISION" = "$EXPECTED_REVISION"

cp cloud.env "$WORK_DIR/cloud.env.previous"

# Stop application traffic before the release backup.
"${COMPOSE[@]}" stop proxy api

if ! ./backup.sh; then
    echo "FAIL: Backup failed; restarting previous release"
    verify_health || true
    exit 1
fi

sed "s|^APP_IMAGE=.*|APP_IMAGE=$NEW_IMAGE|" \
    "$WORK_DIR/cloud.env.previous" \
    > "$WORK_DIR/cloud.env.new"

chmod 600 "$WORK_DIR/cloud.env.new"

mv "$WORK_DIR/cloud.env.new" cloud.env

if verify_health; then
    printf '%s\n' "$CURRENT_IMAGE" > previous-image.txt

    printf '%s\n' "$NEW_IMAGE" > current-image.txt

    printf '%s SUCCESS %s\n' \
        "$(date -Iseconds)" "$NEW_IMAGE" \
        >> release-history.txt

    echo "PASS: New application release healthy"
    exit 0
fi

echo "FAIL: New release unhealthy; restoring previous image"

cp "$WORK_DIR/cloud.env.previous" cloud.env
chmod 600 cloud.env

if verify_health; then
    printf '%s ROLLBACK %s\n' \
        "$(date -Iseconds)" "$CURRENT_IMAGE" \
        >> release-history.txt

    echo "PASS: Previous release restored"
else
    echo "CRITICAL: Automatic rollback verification failed"
fi

exit 1