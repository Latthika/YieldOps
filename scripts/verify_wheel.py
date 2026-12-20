"""Build and smoke-test a wheel from an isolated source copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="yieldops-wheel-") as directory:
        temporary = Path(directory)
        source = temporary / "source"
        source.mkdir()
        for name in ("pyproject.toml", "README.md"):
            shutil.copy2(ROOT / name, source / name)
        shutil.copytree(
            ROOT / "src",
            source / "src",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.egg-info"),
        )
        wheels = temporary / "wheels"
        target = temporary / "installed"
        subprocess.run(
            [
                "uv",
                "build",
                "--wheel",
                "--python",
                sys.executable,
                "--out-dir",
                str(wheels),
                str(source),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        (wheel,) = wheels.glob("*.whl")
        subprocess.run(
            ["uv", "pip", "install", "--no-deps", "--target", str(target), str(wheel)],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        environment = os.environ.copy()
        environment.pop("PYTHONPATH", None)
        smoke = """
import pathlib, sys
sys.path.insert(0, sys.argv[1])
from yieldops.inference.simulator import SimulatedInferenceBackend
from yieldops.common.schemas import InferenceRequest
import yieldops
assert pathlib.Path(yieldops.__file__).resolve().is_relative_to(pathlib.Path(sys.argv[1]).resolve())
assert SimulatedInferenceBackend().infer(InferenceRequest(prompt="synthetic wheel smoke")).telemetry.success
"""
        subprocess.run(
            [sys.executable, "-I", "-c", smoke, str(target)],
            cwd=temporary,
            env=environment,
            check=True,
        )
    print("Installed wheel inference smoke passed")


if __name__ == "__main__":
    main()
