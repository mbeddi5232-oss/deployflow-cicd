"""Release input checks must fail before Docker can change a service."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SHELL = shutil.which("sh")
TAG = "ghcr.io/mbeddi5232-oss/deployflow-cicd:sha-" + "a" * 40
DIGEST = "sha256:" + "b" * 64

pytestmark = pytest.mark.skipif(SHELL is None, reason="Release scripts need a POSIX shell")


@pytest.mark.parametrize(
    ("args", "error"),
    [
        ([], "Usage"),
        ([TAG, DIGEST, "extra"], "Usage"),
        ([TAG[:-1]], "Invalid repository"),
        ([TAG + "\nother"], "Invalid repository"),
        ([TAG.replace("mbeddi5232-oss", "someone")], "Invalid repository"),
        ([TAG.split(":sha-")[0] + ":latest"], "Invalid repository"),
        ([TAG, DIGEST[:-1]], "Invalid digest"),
        (["--offline", TAG], "requires a previously verified digest"),
    ],
)
def test_invalid_release(args: list[str], error: str) -> None:
    result = subprocess.run(
        [SHELL, "scripts/deploy.sh", *args], cwd=ROOT, text=True, capture_output=True, timeout=5
    )
    assert result.returncode != 0
    assert error in result.stderr


@pytest.mark.parametrize("port", ["0", "65536", "8000:8001", "08000", "eight"])
def test_invalid_host_port(port: str) -> None:
    result = subprocess.run(
        [SHELL, "scripts/deploy.sh", "--offline", TAG, DIGEST],
        env={**os.environ, "DEPLOYFLOW_PORT": port, "COMPOSE_PROJECT_NAME": "deployflow-test"},
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=5,
    )
    assert result.returncode != 0
    assert "Invalid port" in result.stderr
