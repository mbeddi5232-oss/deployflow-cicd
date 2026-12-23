"""Regression checks for the image publication gate."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from scripts.check_metrics import validate_scrape


def test_scrape_gate_requires_both_health_metrics() -> None:
    with TestClient(create_app()) as client:
        client.get("/health")
        body = client.get("/metrics").text
    validate_scrape(body)
    for family in ("deployflow_http_requests", "deployflow_http_request_duration_seconds"):
        with pytest.raises(RuntimeError, match="Missing health"):
            validate_scrape(body.replace(family, "unexpected_family"))
    with pytest.raises(RuntimeError, match="Scrapes must not count"):
        validate_scrape(body.replace('route="/health"', 'route="/metrics"'))
