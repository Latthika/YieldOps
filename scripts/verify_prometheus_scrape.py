"""Verify the Compose scrape configuration against a temporary local API."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def wait_for(url: str, process: subprocess.Popen, timeout: float = 20) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and process.poll() is None:
        try:
            if httpx.get(url, timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    raise RuntimeError(f"service did not become ready: {url}")


def stop(process: subprocess.Popen | None) -> None:
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def verify(
    prometheus: Path,
    promtool: Path,
    on_ready: Callable[[str], dict[str, object]] | None = None,
    sustained: bool = False,
) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="yieldops-scrape-") as temporary:
        directory = Path(temporary)
        api_port, prometheus_port = free_port(), free_port()
        while prometheus_port == api_port:
            prometheus_port = free_port()
        key = secrets.token_urlsafe(32)
        key_file = directory / "api-key"
        key_file.write_text(key)
        key_file.chmod(0o600)
        config = (ROOT / "monitoring/prometheus.yml").read_text()
        config = config.replace('"yieldops-api:8000"', f'"127.0.0.1:{api_port}"')
        config = config.replace("/run/secrets/yieldops_api_key", str(key_file))
        config = config.replace(
            "/etc/prometheus/yieldops-alerts.yml",
            str(ROOT / "monitoring/yieldops-alerts.yml"),
        )
        config = config.replace("15s", "1s")
        config_file = directory / "prometheus.yml"
        config_file.write_text(config)
        subprocess.run(
            [str(promtool), "check", "config", str(config_file)],
            check=True,
            capture_output=True,
        )
        environment = os.environ.copy()
        for name in list(environment):
            if name.startswith(("YIELDOPS_", "OTEL_")):
                del environment[name]
        environment.update(PYTHONPATH=str(ROOT / "src"), YIELDOPS_API_KEY=key)
        api = prometheus_process = None
        stop_traffic = threading.Event()
        traffic = None
        try:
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
                env=environment,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wait_for(f"http://127.0.0.1:{api_port}/health", api)
            with httpx.Client(
                base_url=f"http://127.0.0.1:{api_port}",
                headers={"Authorization": f"Bearer {key}"},
            ) as client:
                client.post(
                    "/v1/inference", json={"prompt": "scrape drill"}
                ).raise_for_status()
            if sustained:

                def generate_traffic() -> None:
                    with httpx.Client(
                        base_url=f"http://127.0.0.1:{api_port}",
                        headers={"Authorization": f"Bearer {key}"},
                        timeout=2,
                    ) as client:
                        while not stop_traffic.is_set():
                            try:
                                client.post(
                                    "/v1/inference",
                                    json={"prompt": "synthetic dashboard sample"},
                                )
                            except httpx.HTTPError:
                                pass
                            stop_traffic.wait(0.1)

                traffic = threading.Thread(target=generate_traffic, daemon=True)
                traffic.start()
            prometheus_process = subprocess.Popen(
                [
                    str(prometheus),
                    f"--config.file={config_file}",
                    f"--storage.tsdb.path={directory / 'data'}",
                    f"--web.listen-address=127.0.0.1:{prometheus_port}",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            base = f"http://127.0.0.1:{prometheus_port}"
            wait_for(f"{base}/-/ready", prometheus_process)
            deadline = time.monotonic() + 15
            dashboard = json.loads(
                (ROOT / "dashboards/yieldops-inference.json").read_text()
            )
            queries = [
                target["expr"]
                for panel in dashboard["panels"]
                for target in panel["targets"]
            ]
            with httpx.Client(base_url=base, timeout=2) as client:
                while time.monotonic() < deadline:
                    response = client.get(
                        "/api/v1/query",
                        params={
                            "query": 'yieldops_inference_requests_total{outcome="success"}'
                        },
                    )
                    response.raise_for_status()
                    results = response.json()["data"]["result"]
                    if results:
                        query_results = []
                        for query in queries:
                            response = client.get(
                                "/api/v1/query", params={"query": query}
                            )
                            response.raise_for_status()
                            query_results.append(response.json()["data"]["result"])
                        if all(query_results):
                            result = {
                                "config_valid": True,
                                "scrape_success": True,
                                "request_count": float(results[0]["value"][1]),
                                "provenance": results[0]["metric"]["provenance"],
                                "dashboard_queries_returned_data": len(query_results),
                            }
                            if on_ready is not None:
                                result.update(on_ready(base))
                            return result
                    time.sleep(0.2)
            raise RuntimeError("Prometheus did not scrape the inference counter")
        finally:
            stop_traffic.set()
            if traffic:
                traffic.join(timeout=5)
            stop(prometheus_process)
            stop(api)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prometheus", type=Path, required=True)
    parser.add_argument("--promtool", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            verify(args.prometheus.resolve(), args.promtool.resolve()), sort_keys=True
        )
    )


if __name__ == "__main__":
    main()
