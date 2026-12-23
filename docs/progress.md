# Progress Log

Last updated: 2026-11-02

## Current status

M1 through M5 are implemented and locally verified. M4 evidence includes two distinct GHCR images, explicit-version deployment, health and CRUD smoke tests, and rollback to the known-good baseline. M5 completes the recruiter-facing documentation, evidence traceability, security review, troubleshooting guidance, and final verification without fabricated screenshots or results.

## Completed work

- Inspected the initial workspace; it was empty and was not a Git repository.
- Initialized the Git repository on `main`; the M1 commit is tracked by `origin/main`.
- Added repository conventions and safety rules in `AGENTS.md`.
- Added Python project metadata and tool configuration in `pyproject.toml`.
- Implemented health and task CRUD endpoints with validated Pydantic models.
- Implemented a thread-safe, process-local task repository.
- Added API tests for health, CRUD lifecycle, missing resources, invalid inputs, ID generation, and stable listing.
- Added a reusable HTTP health smoke test for local and future deployment verification.
- Added architecture, milestones, and initial project documentation.
- Added a pinned, multi-stage Dockerfile that installs from an offline wheel set and runs as UID/GID `10001`.
- Added a minimal `.dockerignore`; the final verified build context transfer was 4.68 kB.
- Added Docker Compose deployment with loopback-only port publishing, health checks, read-only root filesystem, dropped capabilities, `no-new-privileges`, init handling, restart behavior, and a PID limit.
- Extended the smoke test to verify health and the complete task CRUD lifecycle with cleanup.
- Documented container build, start, smoke-test, stop, and troubleshooting workflows.
- Reviewed the complete M2 diff, revalidated the Compose model, and confirmed that no project containers remain running.
- Audited tracked and untracked M2 content for common secret and private-key patterns; none were found.
- Added CI triggers for pull requests and pushes to `main` with concurrency cancellation and job timeouts.
- Added Ruff lint, Ruff format, pytest, Docker build, and Trivy scan jobs.
- Limited workflow permissions to `contents: read`, disabled persisted checkout credentials, and pinned every external action to a full commit SHA.
- Defined a blocking Trivy policy for fixable `HIGH` and `CRITICAL` OS and library vulnerabilities.
- Upgraded FastAPI to 0.162 and the test client to `httpx2` after Trivy identified three fixable Starlette vulnerabilities in the previous dependency line.
- Added a trusted `main` publishing job that runs only after quality and container-security jobs succeed.
- Limited package write permission to the publishing job; pull-request workflows remain read-only and never authenticate to GHCR.
- Added full-commit `sha-<40-character-commit>` image tags, OCI source and revision labels, an exact-candidate Trivy scan, and fail-closed tag-reuse protection.
- Added explicit image selection to Compose and a deployment script that pulls one immutable version, starts it with `--no-build`, waits for health, and runs the complete CRUD smoke test.
- Documented GHCR access, version selection, deployment failure inspection, known-good version recording, and rollback without rebuilding source.
- Removed host bind paths from the deployment smoke step by streaming the test source over standard input, resolving Git-for-Windows path conversion without adding a Linux-specific branch.

## Environment inspection

| Prerequisite | Result |
| --- | --- |
| Git | Installed: 2.56.0.windows.2 |
| Python | Missing from `PATH`; Windows Store alias responded instead |
| Python launcher (`py`) | Missing |
| pip | Missing |
| Ruff | Missing |
| pytest | Missing |
| Docker CLI and engine | Installed: 29.9.2; Desktop engine was initially stopped and was started for verification |
| Docker Compose | Installed: v5.6.1 |
| Trivy | Missing from host `PATH`; containerized v0.76.1 verified |
| GitHub CLI (`gh`) | Missing |
| Git repository | `main` tracks `origin/main` at `https://github.com/mbeddi5232-oss/deployflow-cicd.git` |

## Verification results

Executed on 2026-11-02 in `python:3.12-slim` because the Windows host has no usable Python installation:

```text
python -m ruff check .
All checks passed!

python -m ruff format --check .
6 files already formatted

python -m pytest
5 passed, 1 warning in 0.65s
```

The warning is an upstream Starlette use of a deprecated AnyIO type alias; it is not emitted by application code and does not affect test behavior.

Real-server smoke verification also passed with Uvicorn running in a Python 3.12 container:

```text
HTTP 200 {"status":"healthy"}
```

## M2 verification results

Commands executed on 2026-11-02:

```powershell
docker compose config --quiet
docker compose build --pull --progress plain
docker compose up --detach --wait --wait-timeout 60
docker compose ps
Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/health
docker compose exec --no-TTY api id
docker inspect <container-id>
docker compose run --rm --no-deps --volume "${PWD}\scripts:/smoke:ro" --env DEPLOYFLOW_BASE_URL=http://api:8000 api python /smoke/smoke_test.py
docker compose logs --no-color --tail 30 api
docker compose down
```

Verified results:

```text
Compose configuration: valid
Image: deployflow-api:local
Image ID: sha256:44298c77edbb063d70286aec7a6ee1c95a6abb9c1c027a47ac6fd3a24c93b9b4
Image size: 252,688,741 bytes
Container state: healthy
Host health request: HTTP 200 {"status":"healthy"}
Runtime identity: uid=10001(deployflow) gid=10001(deployflow)
ReadonlyRootfs=true
CapDrop=["ALL"]
NoNewPrivs=1
PidsLimit=100
Health smoke test: passed
CRUD smoke test: create, list, read, update, delete, and final 404 passed
Post-smoke GET /tasks: HTTP 200 []
Compose shutdown: container and project network removed successfully
```

Final source verification in `python:3.12-slim`:

```text
Ruff lint: passed
Ruff format check: 6 files already formatted
pytest: 5 passed, 1 warning in 0.65s
```

The first source verification attempt found one overlong line and one `SIM105` cleanup pattern in the new smoke script. Both were corrected before the final passing run.

## M3 verification results

Workflow dependencies were resolved from their official repositories and pinned as follows:

```text
actions/checkout v7.0.1: 3d3c42e5aac5ba805825da76410c181273ba90b1
actions/setup-python v7.1.0: 6d4fd22b20465ccc0f7354476588e8df7c9ca0e0
aquasecurity/trivy-action v0.36.0: ed142fd0673e97e23eac54620cfb913e5ce36c25
Trivy: v0.76.1
```

Commands executed locally on 2026-11-02:

```powershell
docker run --rm --volume "${PWD}:/repo:ro" --workdir /repo rhysd/actionlint:1.7.12 -color
docker run --rm --volume "${PWD}:/workspace" --workdir /workspace python:3.12-slim sh -c "python -m pip install --disable-pip-version-check --quiet -e '.[dev]' && python -m ruff check . && python -m ruff format --check . && python -m pytest"
docker build --pull --tag deployflow-ci:local-m3 .
docker run --rm --volume /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.76.1 image --exit-code 1 --ignore-unfixed --scanners vuln --pkg-types os,library --severity HIGH,CRITICAL deployflow-ci:local-m3
docker compose build
docker compose up --detach --wait --wait-timeout 60
docker compose run --rm --no-deps --volume "${PWD}\scripts:/smoke:ro" --env DEPLOYFLOW_BASE_URL=http://api:8000 api python /smoke/smoke_test.py
docker compose down
```

Verified results:

```text
actionlint 1.7.12: passed with no findings
Ruff lint: passed
Ruff format check: 6 files already formatted
pytest: 5 passed in 0.75s with no warnings
Docker build: passed
Final CI image: sha256:04781eb14a5731edd571457b2fe84b5e1aa94d6e39d1619dfc3901cdab1d9a04
Trivy 0.76.1: 0 HIGH, 0 CRITICAL findings after remediation
Compose health regression: passed
Health and CRUD smoke regression: passed
Compose shutdown: passed
```

The initial Trivy run correctly failed with three fixable `HIGH` Starlette findings: CVE-2025-62727, CVE-2026-48818, and CVE-2026-54283. Upgrading from FastAPI 0.115/Starlette 0.46.2 to FastAPI 0.162/Starlette 1.10.0 resolved all three without weakening the policy.

Checks that require GitHub Actions and were not run locally:

- Trigger behavior for an actual pull request and push to `main`.
- Action download and execution on GitHub-hosted `ubuntu-24.04` runners.
- GitHub cache behavior and displayed job/status-check results.
- End-to-end confirmation that repository Actions settings allow the pinned Aqua Security action.

## M4 verification results

The publishing and deployment implementation was reviewed for trusted-ref isolation, least-privilege permissions, immutable version selection, fail-closed behavior, and rollback reproducibility.

Commands executed locally on 2026-11-02:

```powershell
docker run --rm --volume "${PWD}:/repo:ro" --workdir /repo rhysd/actionlint:1.7.12 -color
docker run --rm --volume "${PWD}:/mnt:ro" koalaman/shellcheck-alpine:v0.11.0 shellcheck /mnt/scripts/deploy.sh
docker run --rm --volume "${PWD}:/mnt:ro" --workdir /mnt alpine:3.22 sh -n scripts/deploy.sh
docker compose config --quiet
$env:DEPLOYFLOW_IMAGE = "ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-2862a9e01c97c171be2637298043d696dfef0d93"
docker compose config --quiet
docker run --rm --volume "${PWD}:/workspace" --workdir /workspace python:3.12-slim sh -c "python -m pip install --disable-pip-version-check --quiet -e '.[dev]' && python -m ruff check . && python -m ruff format --check . && python -m pytest"
docker build --pull --tag deployflow-ci:local-m4 .
docker run --rm --volume /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.76.1 image --exit-code 1 --ignore-unfixed --scanners vuln --pkg-types os,library --severity HIGH,CRITICAL deployflow-ci:local-m4
docker compose up --detach --no-build --force-recreate --wait --wait-timeout 60
docker compose run --rm --no-deps --volume "${PWD}\scripts:/smoke:ro" --env DEPLOYFLOW_BASE_URL=http://api:8000 api python /smoke/smoke_test.py
docker compose down
```

Verified results:

```text
actionlint 1.7.12: passed with no findings
ShellCheck 0.11.0: passed with no findings
POSIX shell syntax: passed
Invalid or abbreviated image reference: rejected with exit code 2
Default Compose configuration: valid
Explicit immutable-image Compose configuration: valid
Ruff lint: passed
Ruff format check: 6 files already formatted
pytest: 5 passed in 0.76s
Docker build: passed
Final M4 image: sha256:d5ebbad18d20ed8bb36250bdee7b1faa0bda3a2b5f929f8699df989f6cd28596
Trivy 0.76.1: passed the fixable HIGH/CRITICAL gate
Explicit-image deployment: healthy
Health and CRUD smoke test: passed
Compose shutdown: passed
```

The explicit deployment test used a local image retagged with the required GHCR commit-reference format. It did not contact GHCR, publish an image, or perform a remote deployment.

### Published M4 artifact verification

Commands executed locally on 2026-11-02 after the approved M4 push:

```powershell
docker pull ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5
$tokenResponse = Invoke-RestMethod -UseBasicParsing -Uri "https://ghcr.io/token?service=ghcr.io&scope=repository%3Ambeddi5232-oss%2Fdeployflow-cicd%3Apull"
$catalog = Invoke-RestMethod -UseBasicParsing -Headers @{ Authorization = "Bearer $($tokenResponse.token)" } -Uri "https://ghcr.io/v2/mbeddi5232-oss/deployflow-cicd/tags/list"
$env:DEPLOYFLOW_IMAGE = "ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5"
docker compose config --quiet
docker compose pull api
docker compose up --detach --no-build --force-recreate --wait --wait-timeout 60
Invoke-RestMethod -UseBasicParsing http://127.0.0.1:8000/health
docker compose run --rm --no-deps --volume "${PWD}\scripts:/smoke:ro" --env DEPLOYFLOW_BASE_URL=http://api:8000 api python /smoke/smoke_test.py
$containerId = docker compose ps --quiet api
docker inspect $containerId --format "{{.Config.Image}} {{.State.Health.Status}}"
docker compose down
```

Verified results:

```text
Anonymous GHCR pull: passed
Published tag: sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5
Registry digest: sha256:607995610eac0044361280e96296df68a472ef742718c83b9a6cfa03a25bd755
GHCR tag catalog: exactly one tag, matching the requested commit
Compose deployment: exact published tag running and healthy
Host health request: status=healthy
Health and CRUD smoke test: passed
Compose shutdown: passed
Rollback: not executed because no second published version exists
```

The original deployment script could not complete under Git for Windows because MSYS rewrote the container path `/smoke/smoke_test.py`; suppressing that rewrite then left the Git-Bash bind source unavailable to Docker. The script was corrected by streaming `scripts/smoke_test.py` to `python -` over standard input, removing both path-sensitive arguments.

### Cross-platform deployment script verification

Commands executed locally on 2026-11-02:

```powershell
docker run --rm --volume "${PWD}:/mnt:ro" koalaman/shellcheck-alpine:v0.11.0 shellcheck /mnt/scripts/deploy.sh
docker run --rm --volume "${PWD}:/mnt:ro" --workdir /mnt alpine:3.22 sh -n scripts/deploy.sh
& "C:\Program Files\Git\bin\sh.exe" scripts/deploy.sh ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5
docker run --rm --volume /var/run/docker.sock:/var/run/docker.sock --volume "${PWD}:/project:ro" --workdir /project docker:29-cli sh scripts/deploy.sh ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5
```

Verified results:

```text
ShellCheck 0.11.0: passed with no findings
POSIX shell syntax: passed
Invalid or mutable reference: rejected with exit code 2
Git-for-Windows deployment: healthy; health and CRUD smoke tests passed
Linux-shell deployment: healthy; health and CRUD smoke tests passed
Both deployments used the exact published e35f639 commit tag
Both Compose projects were removed successfully after verification
```

The two-version rollback procedure is documented in `docs/deployment.md`. At this verification point, the first image was the only published version, so no rollback was claimed. The later approved push produced the second image used in the verified rollback sequence below.

### Two-version GHCR rollback verification

GitHub Actions run `41494769554` for commit `a7f2b2437c8eba0daa7a4ef29bac46301d7df848` was monitored to completion on 2026-11-02. The Ruff and pytest, container build and Trivy scan, and immutable GHCR publishing jobs all completed with conclusion `success`.

Commands executed locally:

```powershell
Invoke-RestMethod -UseBasicParsing -Headers $githubHeaders -Uri "https://api.github.com/repos/mbeddi5232-oss/deployflow-cicd/actions/runs/41494769554/jobs?per_page=100"
Invoke-RestMethod -UseBasicParsing -Headers $ghcrHeaders -Uri "https://ghcr.io/v2/mbeddi5232-oss/deployflow-cicd/tags/list"
docker pull ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5
docker pull ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-a7f2b2437c8eba0daa7a4ef29bac46301d7df848
docker image inspect ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5
docker image inspect ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-a7f2b2437c8eba0daa7a4ef29bac46301d7df848
& "C:\Program Files\Git\bin\sh.exe" scripts/deploy.sh ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5
& "C:\Program Files\Git\bin\sh.exe" scripts/deploy.sh ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-a7f2b2437c8eba0daa7a4ef29bac46301d7df848
& "C:\Program Files\Git\bin\sh.exe" scripts/deploy.sh ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5
docker compose down
```

Published image evidence:

| Role | Commit tag | Registry digest | OCI revision label |
| --- | --- | --- | --- |
| Baseline | `sha-e35f6393d6be2157ab9efcfa3a2c0a6527364eb5` | `sha256:607995610eac0044361280e96296df68a472ef742718c83b9a6cfa03a25bd755` | `e35f6393d6be2157ab9efcfa3a2c0a6527364eb5` |
| Candidate | `sha-a7f2b2437c8eba0daa7a4ef29bac46301d7df848` | `sha256:d672768378b6d8e86863d2de634d76fed57b645860040c28f7a2b4711a343bac` | `a7f2b2437c8eba0daa7a4ef29bac46301d7df848` |

Verified deployment results:

```text
Baseline deployment: exact tag and digest confirmed; container healthy; host health passed; CRUD smoke passed
Candidate deployment: exact tag and digest confirmed; container healthy; host health passed; CRUD smoke passed
Rollback to baseline: exact baseline tag and digest confirmed; container healthy; host health passed; CRUD smoke passed
Rollback result: passed without rebuilding source
Cleanup: Compose container and network removed successfully
```

Remote verification still required:

- Confirm pull-request runs skip registry authentication and publishing.
- Confirm the package is linked to the repository and has the intended visibility.
- Any deployment to a non-local host requires separate approval and verification.

## M5 verification results

The repository was reviewed from a recruiter's perspective for immediate project comprehension, evidence quality, reproducibility, architecture accuracy, security controls, operational guidance, limitations, and credible production evolution.

Completed M5 documentation work:

- Added a live CI badge linked to the real workflow; the badge returned HTTP 200 with SVG content.
- Linked successful Actions run `41494769554` and the public GHCR package; all evidence URLs returned HTTP 200.
- Reorganized the README around demonstrated engineering value, verified evidence, quick starts, delivery flow, security controls, limitations, troubleshooting, and repository navigation.
- Corrected the architecture diagram and narrative to show the read-only pull-request path and the trusted `main` publishing path.
- Converted the rollback plan into a verified two-version record while retaining safe repeat instructions.
- Updated all milestone checklists without claiming screenshots, a license, or remote-host deployment.

Commands executed locally on 2026-11-02:

```powershell
docker run --rm --volume "${PWD}:/repo:ro" --workdir /repo rhysd/actionlint:1.7.12 -color
docker run --rm --volume "${PWD}:/mnt:ro" koalaman/shellcheck-alpine:v0.11.0 shellcheck /mnt/scripts/deploy.sh
docker run --rm --volume "${PWD}:/mnt:ro" --workdir /mnt alpine:3.22 sh -n scripts/deploy.sh
docker compose config --quiet
docker run --rm --volume "${PWD}:/workspace" --workdir /workspace python:3.12-slim sh -c "python -m pip install --disable-pip-version-check --quiet -e '.[dev]' && python -m ruff check . && python -m ruff format --check . && python -m pytest"
docker build --pull --tag deployflow-ci:local-m5 .
docker run --rm deployflow-ci:local-m5 cat /etc/os-release
docker run --rm --volume /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.76.1 image --exit-code 1 --ignore-unfixed --scanners vuln --pkg-types os,library --severity HIGH,CRITICAL deployflow-ci:local-m5
docker compose up --detach --no-build --force-recreate --wait --wait-timeout 60
docker compose run --rm --no-deps --volume "${PWD}\scripts:/smoke:ro" --env DEPLOYFLOW_BASE_URL=http://api:8000 api python /smoke/smoke_test.py
docker compose down
```

Verified results:

```text
actionlint 1.7.12: passed with no findings
ShellCheck 0.11.0: passed with no findings
POSIX shell syntax: passed
Invalid or mutable image reference: rejected with exit code 2
Default and explicit-image Compose configurations: valid
Ruff lint: passed
Ruff format check: 6 files already formatted
pytest: 5 passed in 0.73s
Docker build: passed
Final local M5 image: sha256:ad9178170f3f5c197150f6bd760a87871252b4570e7678f29382c6dbf026815b
Runtime base: Debian GNU/Linux 12 Bookworm
Trivy 0.76.1: 0 HIGH, 0 CRITICAL OS or Python findings
Container health and host health: passed
CRUD smoke test: passed
Runtime identity: UID 10001
Runtime hardening: read-only root filesystem, no-new-privileges, all capabilities dropped, PID limit 100
Compose shutdown: passed
Local Markdown links: passed
CI badge and external evidence links: HTTP 200
```

The M5 review found that the previous Dockerfile digest labeled as `slim-bookworm` actually resolved to the official Python `slim-trixie` image. The root cause was a digest/tag mismatch: Docker honors the digest even when the textual tag names another distribution. The pin was corrected from `sha256:b18b261e...` to the verified `python:3.12.16-slim-bookworm` index `sha256:e697c818...`. The rebuilt image reports Bookworm and passed the blocking Trivy scan.

## Blockers

- Host-native development still requires Python 3.12+ with the development dependencies installed. Container-based verification is available because Docker Desktop is running.
- Trivy is not installed on the Windows host; the pinned containerized Trivy 0.76.1 scan passed locally.
- GitHub CLI is optional for local development but would simplify authenticated repository and workflow inspection in later milestones.

## Next verification commands

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m ruff format --check .
.\.venv\Scripts\python -m pytest
```

## M6 — Release verification and recovery

2026-12-23 · Local working tree based on `c041e37`. Docker Desktop 29.9.2 and Compose v5.6.1 on Windows. No push, GHCR publication or GitHub Actions run for these changes.

### Audit and changes

The prior workflow scanned images without starting them. The deployment script exited on smoke failure after replacing the running version. A commit tag was the only deployment selector. The revised workflow runs the same verification path before publication and during local delivery. A release checks the tag, revision and optional recorded digest before selecting a digest for Compose. Recovery is attempted once after a failed switch, with a nonzero release result even when service is restored.

### Local results

- Python 3.12 disposable container, `python -m ruff check .`, `python -m ruff format --check .`, `python -m pytest -q` — 18 passed (5 API tests and 13 release input cases). FastAPI emitted one OpenTelemetry deprecation warning.
- `actionlint` 1.7.12 and ShellCheck 0.11.0 on both release scripts and the drill passed. `docker compose config --quiet` passed.
- `deployflow-m6-check` on 127.0.0.1:18761 — A from cache, B pulled from GHCR, A restored offline using the two M4 commit tags and digests in [the runbook](deployment.md#verified-two-version-rollback). Host health returned 200 and network health and CRUD passed. Ubuntu 26.04.1 under WSL2 repeated the switch and restoration with Linux sh and curl using a temporary link to docker.exe and the same Docker Desktop daemon. This was not an independent Linux server or SSH deployment.
- `sh tests/rollback_drill.sh` on port 18763 — wrong digest rejected with the original container ID intact. A disposable smoke client required HTTP 200 on an intentionally absent route on B. The actual 404 caused release failure, automatic rollback to A and successful host and CRUD checks. Rechecked the running digest after rollback. Both images were unchanged. The drill removed its disposable Compose resources.
- The release exercise used historical published images. The local build below was checked separately. The revised workflow still requires an authorized push and remote observation. Neither WSL nor the CI configuration establishes a production deployment.

### Image refresh and scan evidence

The original base digest `e697c818…` kept outdated Debian packages even after fixes became available. Trivy 0.76.1 identified 20 fixable HIGH package findings on Debian and none in Python. These are package findings, not a count of unique CVEs. The refreshed official `python:3.12.16-slim-bookworm` digest `sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2` retained Debian 12.15 Bookworm and Python 3.12.16. For example, zlib1g advanced from `1:1.2.13.dfsg-1` to `1:1.2.13.dfsg-1+deb12u1`.

Both images were exported using `docker image save` and scanned via Trivy's archive input with the same DB (updated 2026-12-23 13:12 UTC). The first comparison attempt encountered a cache lock while the old scan was active. Repeating the new scan after it finished gave exit 0. No policy changes or exception lists were added.

| Local build | Fixable HIGH / CRITICAL, OS and library | Gate |
| --- | --- | --- |
| deployflow-ci:local-m6 | 20 / 0 | Failed |
| deployflow-ci:verified-m6 | 0 / 0 | Passed |

Scan options: `image --exit-code 1 --ignore-unfixed --scanners vuln --pkg-types os,library --severity HIGH,CRITICAL`. This is a dated result for a filtered policy. Unfixed and lower-severity findings were outside the check.

Reproduction with a local Trivy CLI and Docker Compose on a disposable host:

```sh
docker build -t deployflow-ci:verified-m6 .
trivy image --exit-code 1 --ignore-unfixed --scanners vuln --pkg-types os,library --severity HIGH,CRITICAL deployflow-ci:verified-m6
export DEPLOYFLOW_IMAGE=deployflow-ci:verified-m6
export COMPOSE_PROJECT_NAME=deployflow-m6-ci
export DEPLOYFLOW_PORT=18762
sh scripts/verify.sh
docker compose down
```

Local image ID `sha256:b660da997d36ddd159487cde3e658c1b1954ce7efb041230337c301ba7b54b9f` matched the running container. Host HTTP 200, API health JSON, CRUD and post-delete 404 passed. Test services and networks were removed. Dependency ranges still permit different future builds.

### Ubuntu release drill

2026-12-23 · Temporary Ubuntu 24.04.5 LTS distribution on WSL2, Docker Engine 29.1.3 and Compose 2.40.3. This second exercise used a native daemon with its own storage at `/var/lib/df-docker`. The login and deployment took place inside the same guest via an SSH key, a pinned host key and a loopback-only SSH listener. This checks the Linux deployment path without claiming a cloud or independent physical host.

The operator ran the [release procedure](deployment.md#release-on-a-local-linux-host) as a non-root user with Docker access, using project `deployflow-lab` on port 18080. Only Compose and the three runtime scripts were copied for deployment. No application source or local build was needed.

| Check | Observed result |
| --- | --- |
| Pull and run A | Digest `60799561…`, host 200, health JSON and CRUD passed |
| Pull and run B | Digest `d6727683…`, host 200, health JSON and CRUD passed |
| Restore A from cache | Full running digest matched A, HTTP 200 and CRUD passed again |
| Run `DEPLOYFLOW_PORT=18763 sh tests/rollback_drill.sh` | Wrong digest rejected before replacement. Controlled 404 on B triggered verified recovery to A. The drill exited 0. |
| Cleanup | Both projects removed. Temporary distribution, SSH keys and export archive removed. |

The updated suite passed 25 tests on Python 3.12, including seven isolated decision tests using command fixtures. These fixtures cover a wrong revision, lock contention, failed preflight, a successful switch, failed first install, recovery and failed recovery. They are separate from the Docker exercise above. Ruff, ShellCheck and actionlint passed. The job-summary shell block generated the expected digest and deployment command for cached image A. Live publication remains a main-only operation.

## M7 — Prometheus integration, 2026-12-23

Local branch `feature/ops-telemetry` based on `daf7cba`. Docker Desktop on Windows. No new publication. The [earlier release PR checks](https://github.com/mbeddi5232-oss/deployflow-cicd/actions/runs/51388437967) covered the previous commit only.

- The first Ruff pass flagged an overlong test line. After splitting it, Ruff lint passed, format reported ten files already formatted and pytest passed 27 tests in Python 3.12. FastAPI emitted an OpenTelemetry deprecation warning.
- Ran `docker compose build api` and `sh scripts/verify.sh` with `COMPOSE_PROJECT_NAME=deployflow-opsguard`, `DEPLOYFLOW_IMAGE=deployflow-api:ops-local`, `DEPLOYFLOW_PORT=18080`. Image ID `sha256:b9cdcf80b654dc743d6b57be5941753301a91cf1c97d98850b0f87e268b45bec` matched the container. Host health returned 200 and network health and CRUD passed, including post-delete 404.
- Scanned that image via a temporary Docker archive with Trivy 0.76.1 and `--exit-code 1 --ignore-unfixed --scanners vuln --pkg-types os,library --severity HIGH,CRITICAL`. Exit 0 for this image and policy.
- OpsGuard successfully probed health and scraped metrics. Stopping only the empty demo instance caused an availability alert. Starting the same container restored both signals. The post-recovery command `sh scripts/verify.sh --check-only` passed again. A separate bad metrics URL caused a scrape warning while HTTP health stayed 200. Both alerts reached the local Alertmanager and cleared. No external notifications were sent.

## Publication check for monitoring, 2026-12-23

[Run 51395636055](https://github.com/mbeddi5232-oss/deployflow-cicd/actions/runs/51395636055) published the earlier instrumented release before this check was added.

Local Python 3.12 container, `python -m ruff check .`, `python -m ruff format --check .` and `python -m pytest -q` passed (28 tests, one upstream OpenTelemetry deprecation warning). Regression tests remove each metric family in turn and simulate a counted scrape.

With project `deployflow-contract` on loopback port 18769, `docker compose build api`, `bash scripts/verify.sh` and the new in-container metrics check passed. Host health returned 200. CRUD included a 404 after deletion. The test project was removed with `docker compose down`.
