"""Run the approved study from a terminal with the key already exported securely."""

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from scripts.quality_live import ROOT, STATE, fingerprint
from scripts.run_quality_local import REVISION


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--approve-paid-study", action="store_true")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--mlx-server", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if not args.approve_paid_study or not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit(
            "Approval and securely exported ANTHROPIC_API_KEY required. No calls sent."
        )
    workspace = ROOT.parent
    snapshot = args.snapshot or (
        workspace / ".cache/huggingface/hub/"
        "models--mlx-community--Qwen2.5-0.5B-Instruct-4bit/snapshots" / REVISION
    )
    server = args.mlx_server or workspace / ".venv/bin/mlx_lm.server"
    if (
        snapshot.name != REVISION
        or not (snapshot / "config.json").is_file()
        or not server.is_file()
    ):
        raise SystemExit(
            "Pinned cached snapshot and installed MLX server required. No calls sent."
        )

    env = os.environ.copy()
    env.update(PYTHONPATH="src:.", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")

    def run(module: str, *arguments: str) -> None:
        child_env = env.copy()
        if (
            module != "scripts.quality_live"
            or not arguments
            or arguments[0] not in ("development", "heldout")
        ):
            child_env.pop("ANTHROPIC_API_KEY", None)
        subprocess.run(
            [sys.executable, "-m", module, *arguments],
            cwd=ROOT,
            env=child_env,
            check=True,
        )

    run("scripts.quality_live", "preflight")
    server_env = env.copy()
    server_env.pop("ANTHROPIC_API_KEY", None)
    # Fail before spending if another service occupies the local server port.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 18081))
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE / "mlx-server.log").open("a") as log:
        proc = subprocess.Popen(
            [
                str(server),
                "--model",
                str(snapshot.resolve()),
                "--host",
                "127.0.0.1",
                "--port",
                "18081",
                "--log-level",
                "ERROR",
            ],
            cwd=ROOT,
            env=server_env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            for _ in range(120):
                if proc.poll() is not None:
                    raise SystemExit("Local MLX server failed before study.")
                try:
                    urllib.request.urlopen(
                        "http://127.0.0.1:18081/v1/models", timeout=1
                    ).close()
                    break
                except OSError:
                    time.sleep(1)
            else:
                raise SystemExit("Local MLX server startup timed out.")
            run("scripts.quality_live", "development", "--approve-paid-study")
            if not (STATE / "policy.json").exists():
                run("scripts.quality_live", "freeze")
            policy = json.loads((STATE / "policy.json").read_text())
            if policy["fingerprint"] != fingerprint():
                raise SystemExit("Frozen policy fingerprint changed.")
            if not (STATE / "heldout-qwen.json").exists():
                run(
                    "scripts.quality_heldout_local",
                    "--snapshot",
                    str(snapshot.resolve()),
                )
            run("scripts.quality_live", "heldout", "--approve-paid-study")
            if not (STATE / "report.json").exists():
                run("scripts.quality_live_report")
            run("scripts.quality_reconcile")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    print(f"Study artifacts remain private in {STATE}. Stop for review.")


if __name__ == "__main__":
    main()
