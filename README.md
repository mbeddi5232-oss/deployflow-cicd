# DeployFlow

[![CI](https://github.com/mbeddi5232-oss/deployflow-cicd/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/mbeddi5232-oss/deployflow-cicd/actions/workflows/ci.yml)

DeployFlow packages a small FastAPI service and tests whether a release can safely replace a running version. GitHub Actions checks the code and container before publishing to GHCR. An operator starts deployment. If a new version fails its HTTP checks, the release script restores and verifies the previous Docker image.

## What This Project Demonstrates

- Typed FastAPI health and task CRUD endpoints with isolated pytest coverage.
- Ruff lint and formatting gates on every pull request and `main` push.
- A pinned multi-stage Docker build with a non-root runtime.
- Docker Compose health checks and runtime hardening.
- Trivy enforcement for fixable `HIGH` and `CRITICAL` vulnerabilities.
- Least-privilege GitHub Actions with full-SHA action pins.
- GHCR publishing only from trusted `main` pushes after all gates pass.
- Full-commit image tags, explicit deployment versions, and no `latest` tag.
- Health and CRUD smoke tests after deployment.
- A running-image check for the request counter and duration histogram used by [OpsGuard](https://github.com/mbeddi5232-oss/opsguard-monitoring/blob/main/docs/deployflow.md).
- Local rollback between two published images, including a controlled failure that triggers automatic recovery.

**Try the release drill** — [Run the two-version lab](docs/deployment.md#release-on-a-local-linux-host) to see an incorrect digest rejected before replacement, then a real HTTP 404 trigger recovery. [Local results](docs/progress.md#m6--release-verification-and-recovery) distinguish the test from a production incident.

## Verified Delivery Evidence

The published images below were used in the local Linux release drill. The [test record](docs/progress.md#ubuntu-release-drill) separates results from the CI configuration.

| Evidence | Verified result |
| --- | --- |
| [GitHub Actions run 41494769554](https://github.com/mbeddi5232-oss/deployflow-cicd/actions/runs/41494769554) | Ruff/pytest, container build/Trivy, and GHCR publishing jobs succeeded for commit `a7f2b2437c8eba0daa7a4ef29bac46301d7df848` |
| [GHCR package](https://github.com/mbeddi5232-oss/deployflow-cicd/pkgs/container/deployflow-cicd) | Two anonymous-pullable, commit-tagged images with distinct digests and matching OCI revision labels |
| Baseline image | `sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5` → `sha256:607995610eac0044361280e96296df68a472ef742718c83b9a6cfa03a25bd755` |
| Candidate image | `sha-a7f2b2437c8eba0daa7a4ef29bac46301d7df848` → `sha256:d672768378b6d8e86863d2de634d76fed57b645860040c28f7a2b4711a343bac` |
| Linux deployment | Ubuntu 24.04 on WSL2 with its own Docker Engine, via localhost SSH. Verified A → B → A with health and CRUD checks. |
| Automatic recovery | An intentionally missing endpoint returned HTTP 404 on B. The release failed, the script restored A and the final smoke tests passed. |

The complete commands and raw result summaries are maintained in [docs/progress.md](docs/progress.md).

## Architecture

DeployFlow is a single-service modular monolith. GitHub Actions validates source and containers, publishes trusted commits to GHCR, and a deployment operator selects a commit-tagged image resolved to a registry digest for Compose. The same deployment path is used for release and rollback.

See [docs/architecture.md](docs/architecture.md) for the Mermaid delivery diagram, runtime design, and engineering decisions.

## API Contract

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Check service health |
| `GET` | `/metrics` | Prometheus counters and duration histograms for the current process |
| `GET` | `/tasks` | List tasks |
| `POST` | `/tasks` | Create a task |
| `GET` | `/tasks/{id}` | Read a task |
| `PUT` | `/tasks/{id}` | Replace a task |
| `DELETE` | `/tasks/{id}` | Delete a task |

Interactive OpenAPI documentation is available at `/docs` while the service is running.

## Monitor a local checkout

[The instrumented release](https://github.com/mbeddi5232-oss/deployflow-cicd/actions/runs/51395636055) includes metrics. The two historical rollback images predate instrumentation. No monitoring stack is required to run DeployFlow.

```powershell
$env:DEPLOYFLOW_IMAGE = 'deployflow-api:ops-local'
$env:DEPLOYFLOW_PORT = '18080'
docker compose -p deployflow-opsguard up -d --build --wait
Invoke-RestMethod http://127.0.0.1:18080/health
(Invoke-WebRequest -UseBasicParsing http://127.0.0.1:18080/metrics).Content
```

A separate OpsGuard instance can probe `/health` and scrape `/metrics` through Docker Desktop. See [the metrics contract](docs/architecture.md#prometheus-metrics). Stop only this project with `docker compose -p deployflow-opsguard down`. The demo stores tasks in memory and loses them on restart. Use a new terminal for other Compose examples.

## Quick Start with Docker Compose

Prerequisite: Docker Engine or Docker Desktop with Docker Compose.

```powershell
docker compose config --quiet
docker compose build --pull
docker compose up --detach --wait --wait-timeout 60
Invoke-RestMethod http://127.0.0.1:8000/health
```

Run the full health and CRUD smoke test without installing Python on the host:

```powershell
docker compose run --rm --no-deps `
  --volume "${PWD}\scripts:/smoke:ro" `
  --env DEPLOYFLOW_BASE_URL=http://api:8000 `
  api python /smoke/smoke_test.py
```

Stop the deployment:

```powershell
docker compose down
```

Set `DEPLOYFLOW_PORT` before startup to use another loopback port.

## Deploy a Published Version

Use a POSIX shell, Docker Compose and curl. Stop the quick start first or choose a free `DEPLOYFLOW_PORT`. The script uses the separate `deployflow-release` project. Supply the full commit tag and preferably its independently recorded digest. The script checks the OCI revision, starts the pinned digest without a build, verifies the host port and runs the CRUD smoke test.

```sh
sh scripts/deploy.sh ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-a7f2b2437c8eba0daa7a4ef29bac46301d7df848 sha256:d672768378b6d8e86863d2de634d76fed57b645860040c28f7a2b4711a343bac
```

Git for Windows can invoke its bundled shell directly:

```powershell
& "C:\Program Files\Git\bin\sh.exe" scripts/deploy.sh ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-a7f2b2437c8eba0daa7a4ef29bac46301d7df848 sha256:d672768378b6d8e86863d2de634d76fed57b645860040c28f7a2b4711a343bac
```

To roll back deliberately, select the known-good version. A failed switch automatically retries the previous verified digest once and still returns a nonzero exit code. Inspect the service with `docker compose -p deployflow-release ps`. See [docs/deployment.md](docs/deployment.md) for image verification, rollback evidence, authentication, and failure handling.

## Local Python Development

Prerequisites: Python 3.12+ and Git.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

Quality checks:

```powershell
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m ruff format --check .
.\.venv\Scripts\python -m pytest
```

On macOS or Linux, invoke the equivalent executables from `.venv/bin`.

## CI/CD Flow

The workflow runs on pull requests and pushes to `main`:

1. **Ruff and pytest** — installs development dependencies, verifies lint and formatting, and runs API tests.
2. **Container build and Trivy scan** — builds and scans the image, starts it with Compose, then checks host health, CRUD and the Prometheus response from the running image.
3. **Publish immutable GHCR image** — runs only for trusted `main` pushes after both previous jobs succeed, repeats the scan, smoke tests and metrics check on the exact candidate before registry login, rejects tag reuse, and pushes one `sha-<full-commit>` tag.

Pull requests never receive package write permission, authenticate to GHCR, or execute the publishing steps.

### Vulnerability Policy

Trivy 0.76.1 scans operating-system and Python packages. CI blocks fixable `HIGH` and `CRITICAL` findings and reports the scan in the job log. Unfixed findings are non-blocking for this MVP because no actionable patch exists; the policy must be reconsidered for a production release. `LOW`, `MEDIUM`, and `UNKNOWN` findings are outside the blocking gate.

## Security Controls

| Area | Control |
| --- | --- |
| Workflow trust | Publishing is job-gated to pushes on `refs/heads/main`; pull requests remain read-only |
| Permissions | Global `contents: read`; only the publish job adds `packages: write` |
| Action integrity | Every external GitHub Action is pinned to a full commit SHA |
| Credentials | Checkout credentials are not persisted; publishing uses the repository-scoped `GITHUB_TOKEN`; no project secret is required |
| Image traceability | Full-commit tag plus OCI source and revision labels; existing or ambiguous tags fail closed |
| Supply chain | Python base image pinned by digest; publish candidate scanned before push |
| Runtime identity | Container runs as UID/GID `10001`, not root |
| Runtime isolation | Read-only root filesystem, dropped capabilities, `no-new-privileges`, PID limit, constrained temporary filesystem |
| Exposure | Compose binds the API to host loopback by default |
| Verification | Application health check and full CRUD smoke test run after deployment and rollback |

## Limitations and Production Evolution

This is a CI/CD portfolio MVP, not a production task platform.

- Task state is in memory and is lost when the container is replaced.
- The API has no authentication, authorization, rate limiting, or tenant isolation.
- Compose provides a single local instance without zero-downtime orchestration.
- The API exports metrics. External monitoring, alerting, TLS termination, DNS, centralized logs and backups remain separate operational concerns.
- Images are vulnerability-scanned but are not yet signed and no SBOM or provenance attestation is published.
- Dependency ranges are constrained but there is no fully locked Python dependency file.

A sensible production path is to add PostgreSQL with migrations and backups, API authentication and authorization, TLS through a managed ingress or reverse proxy, structured observability, environment approvals, signed images with SBOM/provenance, and a deployment platform selected from actual scale and availability requirements. Kubernetes is intentionally not introduced without those requirements.

## Troubleshooting

| Symptom | Check or resolution |
| --- | --- |
| Port 8000 is unavailable | Set `DEPLOYFLOW_PORT` before `docker compose up` |
| Container is unhealthy | Run `docker compose ps` and `docker compose logs --tail 100 api` |
| Compose model is invalid | Run `docker compose config` and inspect missing or malformed environment values |
| GHCR pull is denied | Confirm package visibility or authenticate with a token that has `read:packages`; never store it in the repository |
| Deployment script rejects an image | Use a lowercase GHCR reference with `sha-` followed by the full 40-character commit |
| Git Bash rewrites container paths | Use the current stdin-based `scripts/deploy.sh`; it contains no smoke-test bind mount |
| CI refuses an existing tag | The immutable tag already exists; investigate the prior run instead of overwriting it |
| Smoke test fails | Check for `Rollback verified`, then confirm the running digest and inspect the release logs |

## Repository Guide

```text
app/                    FastAPI application, models, and repository
tests/                  API and deployment tests, including the opt-in rollback drill
scripts/smoke_test.py   dependency-free health and CRUD smoke test
scripts/deploy.sh       digest selection, preflight and automatic recovery
scripts/verify.sh       shared CI and deployment checks
.github/workflows/      CI, security scan, and trusted GHCR publication
Dockerfile              pinned multi-stage non-root image
compose.yaml            health check and runtime hardening
docs/architecture.md    system design and decisions
docs/deployment.md      deployment, evidence checks, and rollback
docs/progress.md        commands and verified results
docs/tasks.md           milestone acceptance criteria
```

## Project Status

M6 release checks and recovery were exercised locally. Pull requests run read-only CI. The publication job is restricted to pushes to main. See [docs/tasks.md](docs/tasks.md) for milestone status.

## License

No license has been selected. No license badge is displayed, and all rights remain reserved until a license file is added.
