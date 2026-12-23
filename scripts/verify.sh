#!/bin/sh
# Shared by CI, deployment and rollback. Use only with locally available images.
set -eu
cd "$(dirname "$0")/.."
: "${DEPLOYFLOW_IMAGE:?Missing image}"
: "${COMPOSE_PROJECT_NAME:?Missing dedicated project}"
export COMPOSE_FILE=compose.yaml
export DEPLOYFLOW_PORT="${DEPLOYFLOW_PORT:-8000}"
expected=$(docker image inspect --format '{{.Id}}' "$DEPLOYFLOW_IMAGE")
if [ "${1:-}" != --check-only ]; then
    docker compose up --detach --no-build --pull never --wait --wait-timeout 60 api
fi
id=$(docker compose ps --quiet api)
actual=$(docker inspect --format '{{.Image}}' "$id")
[ "$expected" = "$actual" ] || { echo "Running image mismatch" >&2; exit 1; }

binding=$(docker compose port api 8000)
[ "$binding" = "127.0.0.1:$DEPLOYFLOW_PORT" ] || { echo "Unexpected binding: $binding" >&2; exit 1; }
url="http://127.0.0.1:$DEPLOYFLOW_PORT/health"
status=$(curl --noproxy '*' --silent --show-error --max-time 5 -o /dev/null -w '%{http_code}' "$url")
[ "$status" = 200 ] || { echo "Host health returned $status" >&2; exit 1; }
echo "Host health: $url -> $status, image ID: $actual"
docker compose run --rm --no-deps --no-TTY --pull never \
    --env DEPLOYFLOW_BASE_URL=http://api:8000 \
    api python - < scripts/smoke_test.py
