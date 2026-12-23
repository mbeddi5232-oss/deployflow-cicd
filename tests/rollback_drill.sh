#!/bin/sh
# Opt-in Docker integration test. Only the throwaway smoke client is modified.
set -eu
cd "$(dirname "$0")/.."
repo=ghcr.io/mbeddi5232-oss/deployflow-cicd
a="$repo:sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5"
b="$repo:sha-a7f2b2437c8eba0daa7a4ef29bac46301d7df848"
da=sha256:607995610eac0044361280e96296df68a472ef742718c83b9a6cfa03a25bd755
db=sha256:d672768378b6d8e86863d2de634d76fed57b645860040c28f7a2b4711a343bac
docker image inspect "$a" "$b" >/dev/null

export COMPOSE_PROJECT_NAME="deployflow-drill-$$"
export DEPLOYFLOW_PORT="${DEPLOYFLOW_PORT:-18763}"
export COMPOSE_FILE=compose.yaml
existing=$(docker compose ps --all --quiet)
[ -z "$existing" ] || { echo "Drill project already in use" >&2; exit 1; }
work=$(mktemp -d)
mkdir "$work/scripts"
cp scripts/deploy.sh scripts/verify.sh scripts/smoke_test.py "$work/scripts/"
# Expose the selected image only inside this disposable Compose project.
sed '/^  api:$/a\
    environment:\
      - DEPLOYFLOW_IMAGE
' compose.yaml > "$work/compose.yaml"
cd "$work"
cleanup() {
    docker compose down || return 1
    rm -f candidate.log compose.yaml scripts/deploy.sh scripts/verify.sh scripts/smoke_test.py
    rmdir scripts
    cd ..
    rmdir "$work"
}
trap cleanup EXIT

sh scripts/deploy.sh --offline "$a" "$da"
before=$(docker compose ps --quiet api)
if sh scripts/deploy.sh --offline "$b" "$da" > candidate.log 2>&1; then
    echo "Mismatched digest accepted" >&2
    exit 1
fi
grep -Fq "Unexpected registry digest" candidate.log
[ "$(docker compose ps --quiet api)" = "$before" ]
echo "Digest mismatch rejected without replacing A."
# Ask B for an intentionally absent endpoint after its normal smoke checks.
cat >> scripts/smoke_test.py <<EOF

if os.environ["DEPLOYFLOW_IMAGE"] == "$repo@$db":
    print("Drill: requiring a deliberately absent endpoint")
    request_json("GET", "/drill-missing", expected_status=200)
EOF
result=0
sh scripts/deploy.sh --offline "$b" "$db" > candidate.log 2>&1 || result=$?
cat candidate.log
grep -Fq "GET /drill-missing returned 404" candidate.log
grep -Fq "Rollback verified: $repo@$da" candidate.log
[ "$result" = 1 ] || { echo "Expected a rejected release, got $result" >&2; exit 1; }
id=$(docker compose ps --quiet api)
[ "$(docker inspect --format '{{.Config.Image}}' "$id")" = "$repo@$da" ]
DEPLOYFLOW_IMAGE="$repo@$da" sh scripts/verify.sh --check-only
echo "Drill passed: rejected B and confirmed A is serving requests."
