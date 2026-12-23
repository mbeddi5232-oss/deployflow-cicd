"""Exercise deploy.sh decisions with isolated commands, without a Docker daemon."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX shell command fixtures")
ROOT = Path(__file__).resolve().parents[1]
REPO = "ghcr.io/mbeddi5232-oss/deployflow-cicd"
COMMIT = "a" * 40
DIGEST = "sha256:" + "b" * 64
PREVIOUS = REPO + "@sha256:" + "c" * 64

# The fake CLI answers only the exact metadata requests used by deploy.sh.
DOCKER = """#!/bin/sh
case "$1 $2" in
    "compose config") exit 0 ;;
    "compose ps") if [ "$SCENARIO" != first ]; then echo existing; fi ;;
    "compose stop") echo stop >> events ;;
    "inspect --format") echo "$PREVIOUS" ;;
    "image inspect")
        case "$4" in
            *RepoDigests*) echo "$CANDIDATE" ;;
            *revision*) echo "$REVISION" ;;
            *) exit 90 ;;
        esac ;;
    *) exit 91 ;;
esac
"""

VERIFY = """#!/bin/sh
if [ "$DEPLOYFLOW_IMAGE" = "$CANDIDATE" ]; then
    echo candidate >> events
    [ "$SCENARIO" = success ]
elif [ "$DEPLOYFLOW_IMAGE" = "$PREVIOUS" ]; then
    if [ "$1" = --check-only ]; then
        echo preflight >> events
        [ "$SCENARIO" != unhealthy ]
    else
        echo restore >> events
        [ "$SCENARIO" != failed_restore ]
    fi
else
    exit 92
fi
"""


@pytest.mark.parametrize(
    ("scenario", "status", "events", "message"),
    [
        ("revision", 1, "", "revision does not match"),
        ("locked", 1, "", "Release locked"),
        ("unhealthy", 1, "preflight", "failed preflight"),
        ("success", 0, "preflight candidate", "Deployment verified"),
        ("first", 1, "candidate stop", "No distinct previous"),
        ("recovered", 1, "preflight candidate restore", "Rollback verified"),
        ("failed_restore", 2, "preflight candidate restore", "Rollback failed"),
    ],
)
def test_release_decision(
    tmp_path: Path, scenario: str, status: int, events: str, message: str
) -> None:
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copyfile(ROOT / "scripts/deploy.sh", scripts / "deploy.sh")
    (scripts / "verify.sh").write_text(VERIFY)
    for tool, body in (("docker", DOCKER), ("curl", "#!/bin/sh\nexit 93\n")):
        command = tmp_path / tool
        command.write_text(body)
        command.chmod(0o700)
    lock = tmp_path / ".deployflow-lock"
    if scenario == "locked":
        lock.mkdir()
    history = tmp_path / "events"
    history.touch()
    result = subprocess.run(
        ["sh", "scripts/deploy.sh", "--offline", REPO + ":sha-" + COMMIT, DIGEST],
        cwd=tmp_path,
        env={
            "PATH": f"{tmp_path}:/usr/bin:/bin",
            "SCENARIO": scenario,
            "PREVIOUS": PREVIOUS,
            "CANDIDATE": REPO + "@" + DIGEST,
            "REVISION": "d" * 40 if scenario == "revision" else COMMIT,
        },
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == status, result.stderr
    assert message in result.stdout + result.stderr
    assert history.read_text().split() == events.split()
    assert lock.exists() == (scenario == "locked")
