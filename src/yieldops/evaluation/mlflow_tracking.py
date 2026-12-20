"""Export aggregate routing results to an explicitly configured MLflow server."""

from __future__ import annotations

import time

import httpx


def log_routing_report(client: httpx.Client, experiment_id: str, report: dict) -> str:
    """Create a run, log aggregate metrics, and mark the run finished or failed."""
    base = "/api/2.0/mlflow"
    created = client.post(
        f"{base}/runs/create",
        json={"experiment_id": experiment_id, "start_time": int(time.time() * 1000)},
    )
    created.raise_for_status()
    run_id = created.json()["run"]["info"]["run_id"]
    timestamp = int(time.time() * 1000)
    metrics = []
    for name, policy in report["policies"].items():
        for key in (
            "accuracy",
            "p95_latency_ms",
            "estimated_cost_per_correct_task_usd",
        ):
            if policy[key] is not None:
                metrics.append(
                    {
                        "key": f"{name}.{key}",
                        "value": float(policy[key]),
                        "timestamp": timestamp,
                        "step": 0,
                    }
                )
    try:
        logged = client.post(
            f"{base}/runs/log-batch",
            json={
                "run_id": run_id,
                "metrics": metrics,
                "params": [
                    {
                        "key": "outcome_provenance",
                        "value": report["outcome_provenance"],
                    },
                    {"key": "cost_provenance", "value": report["cost_provenance"]},
                    {"key": "task_count", "value": str(report["task_count"])},
                    {
                        "key": "difficulty_threshold",
                        "value": str(report["difficulty_threshold"]),
                    },
                ],
            },
        )
        logged.raise_for_status()
    except Exception:
        client.post(
            f"{base}/runs/update",
            json={
                "run_id": run_id,
                "status": "FAILED",
                "end_time": int(time.time() * 1000),
            },
        ).raise_for_status()
        raise
    completed = client.post(
        f"{base}/runs/update",
        json={
            "run_id": run_id,
            "status": "FINISHED",
            "end_time": int(time.time() * 1000),
        },
    )
    completed.raise_for_status()
    return run_id
