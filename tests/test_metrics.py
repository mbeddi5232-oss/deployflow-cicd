"""The public metrics contract must stay bounded and exclude request data."""

from fastapi.testclient import TestClient
from prometheus_client.parser import text_string_to_metric_families

from app.main import create_app


def test_metrics_use_templates_and_omit_sensitive_input() -> None:
    with TestClient(create_app()) as client:
        client.get("/tasks/987654?value=hidden-query")
        client.get("/tasks/654321")
        client.get("/private-path")
        client.post("/tasks", json={"title": "hidden-title"})
        client.post("/tasks", json={})
        client.get("/health")
        client.get("/metrics")
        scrape = client.get("/metrics")

    assert scrape.status_code == 200
    assert scrape.headers["content-type"].startswith("text/plain")
    for value in (
        "/tasks/987654",
        "/tasks/654321",
        "hidden-query",
        "private-path",
        "hidden-title",
        "/metrics",
    ):
        assert value not in scrape.text
    samples = [s for family in text_string_to_metric_families(scrape.text) for s in family.samples]
    counts = {
        (s.labels["method"], s.labels["route"], s.labels["status"]): s.value
        for s in samples
        if s.name == "deployflow_http_requests_total"
    }
    assert counts == {
        ("GET", "/tasks/{task_id}", "404"): 2,
        ("GET", "unmatched", "404"): 1,
        ("POST", "/tasks", "201"): 1,
        ("POST", "/tasks", "422"): 1,
        ("GET", "/health", "200"): 1,
    }
    assert sum(s.value for s in samples if s.name.endswith("_duration_seconds_count")) == 6


def test_metrics_are_isolated_and_observe_failures() -> None:
    app = create_app()

    @app.get("/failure")
    def failure() -> None:
        raise RuntimeError("test-only failure")

    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/failure").status_code == 500
        assert 'status="500"' in client.get("/metrics").text
    with TestClient(create_app()) as client:
        assert 'route="' not in client.get("/metrics").text
        assert "/metrics" not in client.get("/openapi.json").json()["paths"]
