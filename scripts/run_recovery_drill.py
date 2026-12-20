"""Exercise backup and restore through a temporary local YieldOps API process."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from yieldops.storage.sqlite_backup import backup_sqlite_database  # noqa: E402
from yieldops.storage.sqlite_restore import restore_sqlite_database  # noqa: E402


def _unused_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def _start(directory: Path, port: int) -> subprocess.Popen:
    environment = os.environ.copy()
    for key in list(environment):
        if key.startswith("YIELDOPS_") or key.startswith("OTEL_"):
            del environment[key]
    environment.update(
        PYTHONPATH=str(ROOT / "src"),
        YIELDOPS_TELEMETRY_DB_PATH=str(directory / "telemetry.sqlite3"),
        YIELDOPS_AGENT_CHECKPOINT_DB_PATH=str(directory / "agents.sqlite3"),
        YIELDOPS_INFERENCE_BACKEND="simulated",
    )
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "yieldops.api.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "error",
        ],
        cwd=ROOT,
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and process.poll() is None:
        try:
            if (
                httpx.get(f"http://127.0.0.1:{port}/health", timeout=0.5).status_code
                == 200
            ):
                return process
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    _stop(process)
    raise RuntimeError("temporary API did not become healthy")


def _stop(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def run_drill() -> dict[str, object]:
    """Use isolated databases and return only aggregate verification results."""
    with tempfile.TemporaryDirectory(prefix="yieldops-recovery-") as temporary:
        directory = Path(temporary)
        port = _unused_port()
        base = f"http://127.0.0.1:{port}"
        process = _start(directory, port)
        try:
            with httpx.Client(base_url=base, timeout=10) as client:
                client.post(
                    "/v1/inference",
                    json={"prompt": "recovery drill", "model_name": "simulated-drill"},
                ).raise_for_status()
                candidate = {
                    "candidate_id": "drill",
                    "model_name": "demo",
                    "concurrency": 2,
                    "p95_latency_ms": 100,
                    "p95_latency_provenance": "measured",
                    "throughput_requests_per_second": 10,
                    "throughput_provenance": "measured",
                    "success_rate": 1,
                    "reliability_provenance": "measured",
                    "quality_accuracy": 0.9,
                    "quality_macro_f1": 0.9,
                    "quality_sample_count": 20,
                    "quality_dataset_id": "drill-fixture",
                    "quality_dataset_provenance": "representative",
                    "quality_metric_provenance": "measured",
                }
                response = client.post(
                    "/v1/agents/optimization/assess",
                    json={
                        "objective": "maximize_throughput",
                        "candidates": [candidate],
                        "constraints": {
                            "max_p95_latency_ms": 200,
                            "min_quality_accuracy": 0.8,
                            "max_error_rate": 0.02,
                        },
                    },
                )
                response.raise_for_status()
                paused = response.json()
                if paused["status"] != "awaiting_approval":
                    raise RuntimeError("workflow did not pause")
        finally:
            _stop(process)
        for name in ("telemetry", "agents"):
            database = directory / f"{name}.sqlite3"
            snapshot = directory / f"{name}.snapshot.sqlite3"
            backup_sqlite_database(database, snapshot)
            restore_sqlite_database(
                snapshot, database, service_stopped=True, overwrite=True
            )
        process = _start(directory, port)
        try:
            with httpx.Client(base_url=base, timeout=10) as client:
                summary = client.get("/v1/telemetry/summary")
                summary.raise_for_status()
                count = summary.json()["request_count"]
                approval = client.post(
                    f"/v1/agents/optimization/{paused['thread_id']}/approval",
                    json={
                        "approval_token": paused["approval_token"],
                        "decision": {"approved": False, "reviewer": "drill"},
                    },
                )
                approval.raise_for_status()
                status = approval.json()["policy_status"]
                if count != 1 or status != "rejected":
                    raise RuntimeError("restored application state did not match")
                return {
                    "telemetry_requests": count,
                    "restored_approval": status,
                    "execution_performed": approval.json()["execution_performed"],
                }
        finally:
            _stop(process)


if __name__ == "__main__":
    print(json.dumps(run_drill(), sort_keys=True))
