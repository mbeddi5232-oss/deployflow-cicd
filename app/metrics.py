"""Per-application Prometheus metrics for a single Uvicorn worker."""

from collections.abc import Awaitable, Callable
from time import perf_counter

from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)

METHODS = {"GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"}


def register_metrics(app: FastAPI) -> None:
    """Measure requests through response headers, excluding the scrape route."""
    registry = CollectorRegistry()
    requests = Counter(
        "deployflow_http_requests_total",
        "HTTP responses by method, route template and status.",
        ("method", "route", "status"),
        registry=registry,
    )
    latency = Histogram(
        "deployflow_http_request_duration_seconds",
        "Seconds until response headers are ready.",
        ("method", "route"),
        registry=registry,
    )

    @app.middleware("http")
    async def observe(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path == "/metrics":
            return await call_next(request)

        start = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            elapsed = perf_counter() - start
            route = getattr(request.scope.get("route"), "path", "unmatched")
            method = request.method if request.method in METHODS else "OTHER"
            requests.labels(method, route, str(status)).inc()
            latency.labels(method, route).observe(elapsed)

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(generate_latest(registry), headers={"Content-Type": CONTENT_TYPE_LATEST})
