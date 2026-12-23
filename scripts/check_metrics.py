"""Check the running candidate's Prometheus contract from inside its container."""

import urllib.request

from prometheus_client.parser import text_string_to_metric_families

BASE = "http://127.0.0.1:8000"


def validate_scrape(body: str) -> None:
    """Require actual health traffic and both native metric families."""
    counter = histogram = False
    for family in text_string_to_metric_families(body):
        for sample in family.samples:
            if sample.labels.get("route") == "/metrics":
                raise RuntimeError("Scrapes must not count as application requests")
            if sample.labels.get("method") != "GET" or sample.labels.get("route") != "/health":
                continue
            if not sample.value > 0:
                continue
            if (
                sample.name == "deployflow_http_requests_total"
                and sample.labels.get("status") == "200"
            ):
                counter = True
            if sample.name == "deployflow_http_request_duration_seconds_count":
                histogram = True
    if not counter or not histogram:
        raise RuntimeError("Missing health request counter or duration histogram")


def main() -> None:
    """Probe the candidate itself. This check needs no external monitoring stack."""
    with urllib.request.urlopen(BASE + "/health", timeout=4) as response:  # noqa: S310
        if response.status != 200:
            raise RuntimeError("Health check failed")
    with urllib.request.urlopen(BASE + "/metrics", timeout=4) as response:  # noqa: S310
        if response.status != 200 or response.headers.get_content_type() != "text/plain":
            raise RuntimeError("Unexpected metrics response")
        validate_scrape(response.read().decode("utf-8"))
    print("Metrics verified: health request counter and duration histogram")


if __name__ == "__main__":
    main()
