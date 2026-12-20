"""Demonstrate the local API and review gate using isolated synthetic fixtures."""

import json
import tempfile
from pathlib import Path

import httpx

from scripts.run_recovery_drill import _start, _stop, _unused_port


def run_demo() -> dict:
    """Exercise real API routes with a simulated backend and fixture evidence."""
    with tempfile.TemporaryDirectory(prefix="yieldops-release-demo-") as directory:
        port = _unused_port()
        process = _start(Path(directory), port)
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", timeout=15
            ) as client:

                def post(path: str, payload: dict) -> dict:
                    response = client.post(path, json=payload)
                    response.raise_for_status()
                    return response.json()

                inference = post(
                    "/v1/inference",
                    {
                        "prompt": "Classify a synthetic support ticket",
                        "model_name": "demo",
                        "task_category": "classification",
                    },
                )
                profile = client.get("/v1/telemetry/profile")
                profile.raise_for_status()
                cost = post(
                    "/v1/telemetry/cost-estimate",
                    {
                        "rates_by_model": {
                            "demo": {
                                "input_usd_per_1k_tokens": 0.001,
                                "output_usd_per_1k_tokens": 0.002,
                            }
                        },
                        "pricing_source": "illustrative fixture",
                    },
                )
                candidate = {
                    "candidate_id": "fixture",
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
                    "quality_sample_count": 50,
                    "quality_dataset_id": "policy-fixture",
                    "quality_dataset_provenance": "synthetic",
                    "quality_metric_provenance": "measured",
                }
                assessment = {
                    "objective": "maximize_throughput",
                    "constraints": {
                        "max_p95_latency_ms": 200,
                        "min_quality_accuracy": 0.8,
                        "max_error_rate": 0.02,
                    },
                    "candidates": [candidate],
                }
                blocked = post("/v1/agents/optimization/assess", assessment)
                assessment["constraints"]["allow_synthetic_quality_evidence"] = True
                paused = post("/v1/agents/optimization/assess", assessment)
                if paused["status"] != "awaiting_approval":
                    raise RuntimeError("expected a review pause")
                decision = post(
                    f"/v1/agents/optimization/{paused['thread_id']}/approval",
                    {
                        "approval_token": paused["approval_token"],
                        "decision": {"approved": False, "reviewer": "demo-reviewer"},
                    },
                )
                if (
                    blocked["recommendation"] is not None
                    or decision["execution_performed"]
                ):
                    raise RuntimeError("unexpected policy outcome")
                return {
                    "provenance": "Inference timings are simulated; rates and candidate evidence are synthetic policy fixtures. Candidate provenance labels are test inputs, not actual measurements.",
                    "inference_telemetry": inference["telemetry"],
                    "workload": profile.json(),
                    "estimated_cost": cost,
                    "blocked": {
                        "policy_status": blocked["policy_status"],
                        "candidate_evaluation": blocked["candidate_evaluation"],
                    },
                    "review": {
                        "recommendation": paused["recommendation"],
                        "policy_status": decision["policy_status"],
                        "execution_performed": decision["execution_performed"],
                    },
                }
        finally:
            _stop(process)


if __name__ == "__main__":
    print(json.dumps(run_demo(), indent=2, sort_keys=True))
