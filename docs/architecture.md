# Architecture

## System Context

DeployFlow is intentionally a single-service application. The Task API provides a small, testable workload while the portfolio project demonstrates the delivery controls around it.

```mermaid
flowchart TB
    Developer[Developer] -->|pull request or push| Repository[GitHub repository]
    Repository --> Quality[Ruff formatting, lint, and pytest]
    Quality -->|success| Container[Build production image]
    Container --> Scan[Trivy vulnerability gate]
    Scan --> RuntimeTest[Start local image and verify HTTP contract]
    RuntimeTest -->|pull request| CIResult[CI result]
    RuntimeTest -->|trusted main push only| Publish[Rebuild, rescan and smoke-test candidate]
    Publish -->|sha-full-commit tag| GHCR[GitHub Container Registry]
    Operator[Deployment operator] -->|select exact image version| Deploy[deploy.sh]
    GHCR -->|resolve and verify digest| Deploy
    Deploy -->|no local build| Compose[Hardened Docker Compose service]
    Compose --> API[FastAPI Task API]
    Deploy --> Smoke[Health and CRUD smoke test]
    Smoke --> API
    Smoke -->|failed switch| Restore[Restore prior digest and verify once]
    Client[API client] -->|HTTP /health and /tasks| API
    Operator -->|select known-good tag| Deploy
```

M6 adds container smoke tests in CI and automatic recovery to the original delivery path. The verified M4 exercise deployed the baseline image, replaced it with a distinct candidate image, and restored the baseline through the same deployment path. Remote-host deployment remains outside the approved scope; the verified exercise ran locally against real GHCR artifacts.

## Runtime Design

The FastAPI process exposes:

- `GET /health` for runtime health checks.
- `GET /tasks` and `GET /tasks/{id}` for reads.
- `POST /tasks`, `PUT /tasks/{id}`, and `DELETE /tasks/{id}` for writes.
- `/docs` for generated OpenAPI documentation.

Tasks are stored in a thread-safe in-memory repository. State is process-local and is lost when the process restarts. This is deliberate for the CI/CD MVP: it removes database operations from the critical path and keeps attention on build, verification, publishing, deployment, and rollback.

## Container Runtime

```mermaid
flowchart LR
    Source[Application source] --> Builder[Python 3.12 wheel builder]
    Builder -->|offline wheel set| Runtime[Minimal runtime image]
    Compose[Docker Compose] --> Runtime
    Compose -->|health check| Health[GET /health]
    Client[Host client] -->|127.0.0.1:8000| Runtime
    Smoke[Ephemeral smoke container] -->|Compose network| Runtime
```

The Dockerfile uses a pinned Python 3.12.16 slim Bookworm image digest in both stages. The builder resolves and builds application wheels; the runtime installs only from that wheel set and does not contain source-control metadata, tests, documentation, or build tools.

The runtime process uses UID/GID `10001`, not root. Compose binds the API only to host loopback, makes the root filesystem read-only, mounts a small temporary `/tmp`, drops all Linux capabilities, enables `no-new-privileges`, limits process count, and waits for an application-level health check.

## Continuous Integration

GitHub Actions runs on pull requests and pushes to `main`. The quality job executes Ruff lint, Ruff formatting verification, and pytest on Python 3.12. The container-security job runs only after quality succeeds, builds the same Dockerfile with a commit-specific local tag, scans the resulting image with Trivy and runs the service under Compose to check the actual HTTP contract. Pull requests stop after this read-only evidence path. A separate publish job is eligible only for trusted pushes to `main` after both jobs succeed.

The workflow defaults to `contents: read`, does not persist checkout credentials, and pins all external actions to immutable full commit SHAs. Only the publish job adds `packages: write`. Fixed `ubuntu-24.04` runners, explicit tool versions, job timeouts, and concurrency cancellation reduce environmental drift and wasted runner time.

Trivy scans OS and Python packages using vulnerability data available at workflow runtime. The gate fails for fixable `HIGH` or `CRITICAL` findings, ignores unfixed findings, and reports results in the job log. This policy prioritizes actionable release-blocking risk while keeping the MVP operational; it must be reconsidered before production use.

## Publishing, Deployment, and Rollback

The publish job is gated at job level to pushes on `refs/heads/main` and depends on successful quality and container-security jobs. Only that job receives `packages: write`; pull-request jobs retain read-only repository access and cannot reach registry authentication. The publish candidate is rebuilt, scanned, labeled with its source and revision, and tagged as `sha-<40-character-commit>`.

Before pushing, the workflow authenticates with the repository-scoped `GITHUB_TOKEN` and queries GHCR. An existing tag causes a hard failure, and ambiguous registry errors fail closed. No mutable branch or `latest` tag is published. After push, the workflow requires a unique matching repository digest and writes the digest and deployment command to the job summary.

Deployment validates the commit tag, digest and OCI revision before switching. The operator can require a previously recorded digest. A distinct running release must pass preflight first. Compose starts the pinned local image without pulling or building. The shared verification script checks image identity, loopback binding, host HTTP health and network CRUD. A failed switch triggers one verified restoration of the previous digest and returns failure to the caller. Task data remains ephemeral and is lost whenever a container is replaced.

Verified evidence is recorded in `docs/progress.md`. GitHub Actions run `41494769554` completed all three jobs successfully. GHCR exposed two images with distinct digests and revision labels matching their commit tags, and the local baseline → candidate → baseline sequence passed health and CRUD checks at every stage.

## Design Decisions

### Single service

A modular monolith is sufficient for one small bounded context. Microservices would add network, deployment, and observability complexity without improving the portfolio evidence.

### Application factory

`create_app` accepts a repository instance. Tests receive isolated state without global resets or external services, while production uses a default in-memory repository.

### Replace semantics for updates

`PUT /tasks/{id}` requires a complete mutable task representation. This keeps the contract explicit. Partial updates can be introduced later only if a real client requires `PATCH`.

### Immutable response models

Stored task models are immutable. Updates create a new value, reducing accidental mutation of shared in-memory state.

### Versioned container images

M4 publishes only commit-derived tags to GHCR. Deployments resolve the tag to a digest and use that digest for Compose and recovery. Workflow checks prevent accidental tag reuse; package administrators must also avoid manual overwrites.

### Container health and smoke testing

The Compose health check runs inside the application container using Python's standard library, so no shell utility such as curl is added to the production image. The external smoke test verifies health and the complete CRUD lifecycle through HTTP, then deletes its task so repeated runs remain isolated.

### Runtime hardening

The image defines the non-root identity; Compose supplies host-specific runtime restrictions. Keeping these concerns separate allows the same immutable image to run under stricter deployment policies later without rebuilding application code.

### Security boundary

No secret belongs in the image or repository. GitHub publishing uses the repository-provided `GITHUB_TOKEN` with job-scoped least-privilege permissions. Pull requests cannot reach registry authentication or publishing. Trivy scans both the CI image and the exact publish candidate before a trusted push reaches GHCR.

### Deliberate exclusions

The MVP has no persistent database, authentication, TLS termination, multi-host scheduler, observability stack, image signing, SBOM publication, or provenance attestation. These are documented evolution paths rather than hidden assumptions. The single service and Compose deployment are intentional until scale, availability, or compliance requirements justify additional infrastructure.

## Prometheus metrics

Each call to `create_app` registers its own Prometheus registry. The existing single-worker Uvicorn command serves both the API and `GET /metrics`. No monitoring process, credentials or outbound connections are required. The registry is in memory. Restarting resets its counters and multiple workers would need an aggregation design.

| Series | Labels | Meaning |
| --- | --- | --- |
| `deployflow_http_requests_total` | method, route, status | Responses, with unhandled exceptions counted as 500 |
| `deployflow_http_request_duration_seconds` | method, route | Histogram of seconds to response headers, including validation and handler execution |

The middleware omits scrapes. It groups task IDs by `/tasks/{task_id}`, unknown paths under `unmatched` and unexpected methods under `OTHER`. It does not export request bodies, exception details or query strings. The health check is counted separately from task traffic. Keep the unauthenticated API and metrics on loopback.

From an independent monitoring stack on Docker Desktop, use the gateway address `host.docker.internal:18080` with the [monitoring example](../README.md#monitor-a-local-checkout). Probe `/health` and scrape `/metrics` independently. A successful probe establishes HTTP availability. Use the CRUD smoke test to check actual task behavior.

### Candidate verification

Both CI image jobs run `docker compose exec -T api python - < scripts/check_metrics.py` after the HTTP smoke test. A GET to /health must produce a positive 200 request count and a positive duration count for that route in the running container. The parser rejects a scrape that includes requests labelled /metrics. This check needs no Prometheus server. It checks instrumentation in the candidate, while [OpsGuard](https://github.com/mbeddi5232-oss/opsguard-monitoring/blob/main/docs/deployflow.md) checks actual collection and alert delivery. The separate rollback verifier still supports pre-instrumentation versions.
