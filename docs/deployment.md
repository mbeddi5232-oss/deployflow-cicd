# Versioned Deployment and Rollback

## Artifact Contract

The trusted `main` publishing job produces one image reference per commit:

```text
ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-<40-character-commit>
```

No `latest` or branch tag is published. The workflow refuses to push when the commit tag already exists and fails closed when it cannot prove that the tag is unused.

Pull-request workflows never receive package write permission, never authenticate to GHCR, and never execute the publish job. The publish job receives only `contents: read` and `packages: write`, uses the repository `GITHUB_TOKEN`, and runs only after quality and image-security checks succeed on a push to `main`.

## GHCR Access

The workflow labels the image with its source repository so the first workflow publication can link the package to this repository. GitHub Container Registry package visibility is managed separately from repository visibility.

- Public packages can be pulled anonymously.
- Private packages require the deployment host to authenticate with a credential that has `read:packages` access.
- Never store a GHCR token in this repository or a Compose file.

Anonymous pulls and the repository package page were verified on 2026-11-02. No remote package setting is changed automatically by this project; package linkage and visibility should still be reviewed after repository or ownership changes.

## Release on a local Linux host

Use a clean checkout of this version on the Docker host, a POSIX shell, curl, Docker Engine and Compose v2 or later with `up --wait` and `run --pull never`. Use the local Docker context. On Windows the same commands run in Git Bash. The API stays on loopback. A release replaces process-local tasks and can briefly interrupt traffic.

First check the host and choose one dedicated project and free port. Keep these settings for all steps. The default release project is `deployflow-release`, separate from the development quick start. Stop a development instance first if it already owns the port.

```sh
docker version
docker compose version
export COMPOSE_PROJECT_NAME=deployflow-release
export DEPLOYFLOW_PORT=8000
docker compose config --quiet
docker compose ps --all
repo=ghcr.io/mbeddi5232-oss/deployflow-cicd
a="$repo:sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5"
b="$repo:sha-a7f2b2437c8eba0daa7a4ef29bac46301d7df848"
da=sha256:607995610eac0044361280e96296df68a472ef742718c83b9a6cfa03a25bd755
db=sha256:d672768378b6d8e86863d2de634d76fed57b645860040c28f7a2b4711a343bac
sh scripts/deploy.sh "$a" "$da"
```

Stop on any nonzero result. Inspect the actual service before advancing.

```sh
docker compose ps
docker inspect --format '{{.Config.Image}} {{.State.Health.Status}}' "$(docker compose ps -q api)"
curl -fsS "http://127.0.0.1:$DEPLOYFLOW_PORT/health"
```

The first image should match `$repo@$da` and be healthy. To rehearse an upgrade and a deliberate rollback, keep the same shell and run:

```sh
sh scripts/deploy.sh "$b" "$db" &&
    sh scripts/deploy.sh --offline "$a" "$da"
```

Repeat the inspection and compare the digest with A. Retain the output before stopping this disposable lab with `docker compose down`. Do not use these historical lab images as a production release recommendation.

### How the release decision works

1. Validate the repository, full commit tag, optional expected digest and host port. Pull unless `--offline` was specified. Offline mode requires the recorded digest and a cached tag. Prefer supplying a digest from a trusted release record. A tag alone only pins what the registry currently returns. For new releases use the tag and digest from the successful publish job summary.
2. Match the local registry digest and OCI revision. Start Compose by digest only. Labels are metadata, not signatures.
3. Before changing versions, test the running rollback target. If that check fails, investigate first. A stopped container is not a rollback target.
4. Use the local image without a build or another pull. Wait for Compose health, compare the actual image ID and port binding, check host HTTP 200, then run the health and CRUD contract through the Compose network.
5. On a failed switch to a different digest, restore and recheck the previous image once. Exit 1 still means the requested release failed, even after recovery. Exit 2 with `Rollback failed` needs immediate investigation. A failed first deployment stops the API. A failed repeat of the same version has no distinct fallback.

The lock covers one checkout. Use a single operator and checkout per project. After an interruption, inspect the running digest and logs. Only clear an empty stale `.deployflow-lock` directory after confirming no deployment is running. A power loss or killed process cannot trigger automatic recovery. This procedure rolls back the image, not data or changed Compose settings.

### Controlled failure exercise

After caching both tags above, run `DEPLOYFLOW_PORT=18763 sh tests/rollback_drill.sh`. The drill uses its own temporary Compose project. It checks that a wrong digest leaves A untouched, then requires an intentionally absent HTTP route only in B's disposable test client. The expected 404 rejects the release. The drill requires a verified rollback message, inspects the restored digest and repeats the smoke tests before cleanup. Neither published image is modified.

For a real independent Ubuntu VM, use an approved guest with its own Docker daemon. Run the same commands from a shell on the guest. Record the guest OS, Docker context, both digests and test results. Do not expose Docker or the API publicly. A WSL client sharing Docker Desktop does not establish independent-host deployment.


## Verified Two-Version Rollback

The published artifacts used in the local rollback exercise were:

| Role | Image tag | Registry digest |
| --- | --- | --- |
| Known-good baseline | `sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5` | `sha256:607995610eac0044361280e96296df68a472ef742718c83b9a6cfa03a25bd755` |
| Candidate | `sha-a7f2b2437c8eba0daa7a4ef29bac46301d7df848` | `sha256:d672768378b6d8e86863d2de634d76fed57b645860040c28f7a2b4711a343bac` |

Both images were produced by successful trusted `main` workflows. Their OCI revision labels matched their full commit tags and their registry digests were distinct. The local sequence baseline → candidate → baseline passed container health, host health, and the complete CRUD smoke test at every stage. Compose resources were removed afterward. The detailed commands and results are preserved in `docs/progress.md`.

## Troubleshooting

| Failure | Diagnostic or action |
| --- | --- |
| Image reference rejected before pull | Use the exact DeployFlow package and full lowercase commit tag from the example |
| `manifest unknown` | Confirm the full commit tag exists in the successful publishing run and GHCR package |
| GHCR returns `denied` | Confirm public visibility or authenticate the host with `read:packages`; never save the token in this repository |
| Compose validation fails | Run `docker compose config` and inspect `DEPLOYFLOW_IMAGE` and `DEPLOYFLOW_PORT` |
| API never becomes healthy | Run `docker compose ps` and `docker compose logs --tail 100 api` |
| Smoke test fails after startup | Preserve the release output and inspect the running digest. Confirm recovery before retrying |
| Port 8000 is occupied | Set `DEPLOYFLOW_PORT` to another loopback port before deployment |
| Git for Windows has no `sh` on `PATH` | Invoke `C:\Program Files\Git\bin\sh.exe` explicitly as shown in the README |
| Rollback loses task data | Expected for this in-memory MVP; production requires persistent storage and backup/restore |

## Stop the Deployment

```sh
docker compose down
```

This removes the project container and network but retains pulled images for later rollback.
