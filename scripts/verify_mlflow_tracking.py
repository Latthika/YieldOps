"""Verify routing export against an isolated local MLflow server."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import httpx

from scripts.verify_prometheus_scrape import ROOT, free_port, stop, wait_for
from yieldops.evaluation.mlflow_tracking import log_routing_report
from yieldops.optimizer.routing import RoutingStudy, evaluate_routing


def verify(executable: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="yieldops-mlflow-") as temporary:
        directory = Path(temporary)
        port = free_port()
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("MLFLOW_")
        }
        environment["HOME"] = str(directory)
        log = (directory / "server.log").open("w")
        process = subprocess.Popen(
            [
                str(executable),
                "server",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--backend-store-uri",
                f"sqlite:///{directory / 'tracking.db'}",
                "--default-artifact-root",
                str(directory / "artifacts"),
                "--workers",
                "1",
            ],
            cwd=directory,
            env=environment,
            stdout=log,
            stderr=log,
        )
        try:
            base = f"http://127.0.0.1:{port}"
            wait_for(f"{base}/health", process, timeout=60)
            with httpx.Client(base_url=base, timeout=15) as client:
                created = client.post(
                    "/api/2.0/mlflow/experiments/create",
                    json={"name": "yieldops-local-check"},
                )
                created.raise_for_status()
                experiment_id = created.json()["experiment_id"]
                study = RoutingStudy.model_validate_json(
                    (ROOT / "experiments/configs/synthetic_routing.json").read_text()
                )
                run_id = log_routing_report(
                    client, experiment_id, evaluate_routing(study)
                )
                fetched = client.get(
                    "/api/2.0/mlflow/runs/get", params={"run_id": run_id}
                )
                fetched.raise_for_status()
                run = fetched.json()["run"]
                metrics = {
                    item["key"]: item["value"] for item in run["data"]["metrics"]
                }
                params = {item["key"]: item["value"] for item in run["data"]["params"]}
                if (
                    run["info"]["status"] != "FINISHED"
                    or params.get("outcome_provenance") != "synthetic"
                    or abs(metrics.get("threshold.accuracy", -1) - 1) > 1e-9
                ):
                    raise RuntimeError("MLflow persisted unexpected results")
                return {
                    "run_finished": True,
                    "metric_count": len(metrics),
                    "parameter_count": len(params),
                    "outcome_provenance": "synthetic",
                }
        finally:
            stop(process)
            log.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mlflow", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.mlflow.resolve()), sort_keys=True))


if __name__ == "__main__":
    main()
