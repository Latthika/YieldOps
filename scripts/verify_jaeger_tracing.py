"""Verify native Jaeger receives and returns a YieldOps request trace."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

import httpx

from scripts.verify_prometheus_scrape import ROOT, free_port, stop, wait_for


def verify(jaeger: Path) -> dict[str, object]:
    ports: set[int] = set()
    while len(ports) < 4:
        ports.add(free_port())
    api_port, query_port, otlp_port, grpc_port = ports
    environment = os.environ.copy()
    for name in list(environment):
        if name.startswith(("YIELDOPS_", "OTEL_")):
            del environment[name]
    environment.update(
        YIELDOPS_JAEGER_LISTEN_HOST="127.0.0.1",
        YIELDOPS_JAEGER_QUERY_PORT=str(query_port),
        YIELDOPS_JAEGER_OTLP_PORT=str(otlp_port),
        YIELDOPS_JAEGER_GRPC_PORT=str(grpc_port),
    )
    api_environment = environment | {
        "PYTHONPATH": str(ROOT / "src"),
        "YIELDOPS_OTLP_TRACES_ENDPOINT": f"http://127.0.0.1:{otlp_port}/v1/traces",
    }
    config = ROOT / "monitoring/jaeger.yaml"
    subprocess.run(
        [str(jaeger), "validate", "--config", str(config)],
        env=environment,
        check=True,
        capture_output=True,
    )
    jaeger_process = api = None
    try:
        jaeger_process = subprocess.Popen(
            [str(jaeger), "--config", str(config)],
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        query = f"http://127.0.0.1:{query_port}"
        wait_for(f"{query}/api/v3/services", jaeger_process, timeout=30)
        api = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "yieldops.api.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(api_port),
                "--log-level",
                "error",
            ],
            env=api_environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        base = f"http://127.0.0.1:{api_port}"
        wait_for(f"{base}/health", api)
        trace_id = secrets.token_hex(16)
        parent_id = secrets.token_hex(8)
        response = httpx.post(
            f"{base}/v1/inference",
            headers={"traceparent": f"00-{trace_id}-{parent_id}-01"},
            json={"prompt": "tracing drill"},
            timeout=5,
        )
        response.raise_for_status()
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            response = httpx.get(f"{query}/api/traces/{trace_id}", timeout=3)
            if response.status_code == 200:
                traces = response.json().get("data", [])
                if traces:
                    spans = traces[0]["spans"]
                    names = {span["operationName"] for span in spans}
                    if {"POST /v1/inference", "inference"}.issubset(names):
                        serialized = json.dumps(spans)
                        if "tracing drill" in serialized:
                            raise RuntimeError("prompt found in exported spans")
                        return {
                            "config_valid": True,
                            "trace_context_preserved": True,
                            "request_and_inference_spans": True,
                            "prompt_excluded": True,
                            "span_count": len(spans),
                            "inference_provenance": "simulated",
                        }
            time.sleep(0.5)
        raise RuntimeError("Jaeger did not return the expected trace spans")
    finally:
        stop(api)
        stop(jaeger_process)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jaeger", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.jaeger.resolve()), sort_keys=True))


if __name__ == "__main__":
    main()
