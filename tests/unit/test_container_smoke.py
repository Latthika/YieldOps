"""Exercise the smoke script's control flow without a Docker daemon."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "smoke_container.sh"


@pytest.mark.parametrize("failure", ["", "run", "inference"])
def test_container_smoke_cleanup(tmp_path: Path, failure: str) -> None:
    docker = tmp_path / "docker"
    docker.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$*" >> "$DOCKER_CALLS"\n'
        'if [ "$1" = run ]; then\n'
        '  [ "$FAILURE" != run ] || exit 1\n'
        "  echo fake-container-id\n"
        "fi\n"
        'if [ "$1" = exec ] && [ "$FAILURE" = inference ]; then\n'
        '  case "$*" in *synthetic*container*) exit 1;; esac\n'
        "fi\n"
    )
    docker.chmod(0o755)
    calls = tmp_path / "calls"
    env = {
        **os.environ,
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "DOCKER_CALLS": str(calls),
        "FAILURE": failure,
    }
    result = subprocess.run(
        ["bash", str(SCRIPT), "yieldops:ci"], env=env, capture_output=True, check=False
    )
    assert (result.returncode == 0) == (failure == "")
    commands = calls.read_text().splitlines()
    assert "--read-only" in commands[0]
    assert "--publish" not in commands[0]
    removals = [command for command in commands if command.startswith("rm ")]
    assert removals == ([] if failure == "run" else ["rm --force fake-container-id"])
