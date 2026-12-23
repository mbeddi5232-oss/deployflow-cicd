#!/bin/sh
# Release an existing artifact. Never build from the deployment checkout.
set -eu

fail() { echo "DeployFlow: $*" >&2; exit 1; }

repo=ghcr.io/mbeddi5232-oss/deployflow-cicd
offline=false
if [ "${1:-}" = --offline ]; then offline=true; shift; fi
[ "$#" -ge 1 ] && [ "$#" -le 2 ] ||
    fail "Usage: sh scripts/deploy.sh [--offline] $repo:sha-<commit> [sha256:<digest>]"

tag=$1
commit=${tag#"$repo:sha-"}
valid_hex() {
    case "$1" in *[!0-9a-f]*) return 1 ;; esac
    [ "${#1}" -eq "$2" ]
}
if [ "$tag" = "$commit" ] || ! valid_hex "$commit" 40; then
    fail "Invalid repository or commit tag"
fi
if [ "$#" = 2 ]; then
    if [ "$2" = "${2#sha256:}" ] || ! valid_hex "${2#sha256:}" 64; then
        fail "Invalid digest"
    fi
elif [ "$offline" = true ]; then
    fail "Offline deployment requires a previously verified digest"
fi

cd "$(dirname "$0")/.."
export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-deployflow-release}"
case "$COMPOSE_PROJECT_NAME" in
    *[!a-z0-9_-]*) fail "Invalid Compose project" ;;
    deployflow-?*) ;;
    *) fail "Use a dedicated deployflow-* Compose project" ;;
esac
export COMPOSE_FILE=compose.yaml
export DEPLOYFLOW_PORT="${DEPLOYFLOW_PORT:-8000}"
case "$DEPLOYFLOW_PORT" in *[!0-9]*|0*) fail "Invalid port" ;; esac
[ "$DEPLOYFLOW_PORT" -le 65535 ] || fail "Invalid port"
for tool in docker curl; do command -v "$tool" >/dev/null || fail "Missing $tool"; done

lock=.deployflow-lock
mkdir "$lock" 2>/dev/null || fail "Release locked. Check for another deployment in this checkout."
trap 'rmdir "$lock"' EXIT
trap 'exit 130' INT TERM HUP

docker compose config --quiet
if [ "$offline" = false ]; then docker pull "$tag"; fi
refs=$(docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$tag")
candidate=$(printf '%s\n' "$refs" | awk -v prefix="$repo@" 'index($0,prefix)==1 {print; exit}')
digest=${candidate#"$repo@sha256:"}
if [ "$digest" = "$candidate" ] || ! valid_hex "$digest" 64; then
    fail "No matching registry digest"
fi
[ "$#" = 1 ] || [ "$candidate" = "$repo@$2" ] || fail "Unexpected registry digest"
revision=$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$candidate")
[ "$revision" = "$commit" ] || fail "Image revision does not match requested commit"
echo "Resolved $tag -> $candidate"

previous=
current=$(docker compose ps --quiet api)
if [ -n "$current" ]; then
    previous=$(docker inspect --format '{{.Config.Image}}' "$current")
    old_digest=${previous#"$repo@sha256:"}
    if [ "$old_digest" = "$previous" ] || ! valid_hex "$old_digest" 64; then
        fail "Existing container is not a digest-pinned DeployFlow release"
    fi
    if [ "$previous" != "$candidate" ]; then
        echo "Checking rollback target before replacement"
        DEPLOYFLOW_IMAGE="$previous" sh scripts/verify.sh --check-only ||
            fail "Current release failed preflight. Investigate before replacing it."
    fi
fi

if DEPLOYFLOW_IMAGE="$candidate" sh scripts/verify.sh; then
    echo "Deployment verified: $candidate"
    exit 0
fi

echo "Candidate failed verification: $candidate" >&2
if [ -n "$previous" ] && [ "$previous" != "$candidate" ]; then
    echo "Restoring $previous" >&2
    if DEPLOYFLOW_IMAGE="$previous" sh scripts/verify.sh; then
        echo "Rollback verified: $previous" >&2
        exit 1
    fi
    echo "Rollback failed. Inspect the service immediately." >&2
    exit 2
fi
if [ -z "$previous" ]; then
    DEPLOYFLOW_IMAGE="$candidate" docker compose stop api || fail "Could not stop failed release"
fi
fail "No distinct previous release available"
