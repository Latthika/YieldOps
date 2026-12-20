"""Log an offline routing study to a user-selected MLflow tracking server."""

import argparse
import os
from pathlib import Path

import httpx

from yieldops.evaluation.mlflow_tracking import log_routing_report
from yieldops.optimizer.routing import RoutingStudy, evaluate_routing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--tracking-url", required=True)
    parser.add_argument("--experiment-id", required=True)
    args = parser.parse_args()
    report = evaluate_routing(RoutingStudy.model_validate_json(args.study.read_text()))
    headers = {}
    if token := os.environ.get("MLFLOW_TRACKING_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with httpx.Client(
        base_url=args.tracking_url, headers=headers, timeout=15
    ) as client:
        run_id = log_routing_report(client, args.experiment_id, report)
    print(f"Logged MLflow run {run_id}")


if __name__ == "__main__":
    main()
