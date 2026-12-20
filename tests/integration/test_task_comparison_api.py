import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from yieldops.agents import service as agent_service
from yieldops.agents.service import AgentWorkflowService
from yieldops.api.main import app

ROOT = Path(__file__).resolve().parents[2]


def test_assessment_api_rejects_mismatched_task_reports():
    report = json.loads(
        (ROOT / "experiments/results/mlx_task_decision_sweep.json").read_text()
    )
    baseline = report | {"results": [report["results"][0]]}
    candidate = report | {
        "results": [report["results"][2]],
        "model_revision": "different-revision",
    }
    payload = {
        "objective": "maximize_throughput",
        "constraints": {
            "max_p95_latency_ms": 600,
            "min_quality_accuracy": 0.8,
            "max_error_rate": 0.02,
            "allow_synthetic_quality_evidence": True,
        },
        "candidates": [
            {
                "candidate_id": "candidate",
                "model_name": report["model"],
                "concurrency": 4,
                "p95_latency_ms": 100,
                "p95_latency_provenance": "measured",
                "throughput_requests_per_second": 10,
                "throughput_provenance": "measured",
                "success_rate": 1,
                "reliability_provenance": "measured",
                "quality_accuracy": 1,
                "quality_macro_f1": 1,
                "quality_sample_count": 6,
                "quality_dataset_id": report["dataset_sha256"],
                "quality_dataset_provenance": "synthetic",
                "quality_metric_provenance": "measured",
            }
        ],
        "task_comparison": {
            "baseline": baseline,
            "candidate": candidate,
            "candidate_id": "candidate",
            "limits": {
                "min_task_accuracy": 0.8,
                "max_p95_ms": 600,
                "max_error_rate": 0.02,
                "min_cost_reduction": 0.1,
                "allow_synthetic": True,
            },
        },
    }
    with TestClient(app) as client:
        response = client.post("/v1/agents/optimization/assess", json=payload)
    assert response.status_code == 422
    assert "model_revision" in response.json()["detail"]


@pytest.mark.parametrize("compare_models", [False, True])
def test_task_comparison_approval_survives_restart(
    tmp_path, monkeypatch, compare_models
):
    # Construct positive test evidence. These values are not model measurements.
    report = json.loads(
        (ROOT / "experiments/results/mlx_task_decision_sweep.json").read_text()
    )
    report["cost_assumptions"]["hourly_usd"] = 1
    for level in report["results"]:
        for trial in level["trials"]:
            trial["correct_tasks"] = trial["requests"]
            trial["elapsed_seconds"] = 10 if level["concurrency"] == 1 else 5
            for group in trial["tasks"].values():
                group["correct"] = group["count"]
    from statistics import median

    trials = report["results"][2]["trials"]
    baseline = report | {"results": [report["results"][0]]}
    candidate = report | {"results": [report["results"][2]]}
    if compare_models:
        environment = {
            "hardware": "fixture-device",
            "serving_engine": "fixture-engine",
            "allocation": "one-device",
        }
        baseline = baseline | {"environment": environment}
        candidate = candidate | {
            "environment": environment,
            "model": "candidate-model",
            "model_revision": "candidate-revision",
            "results": [report["results"][2] | {"concurrency": 1}],
        }
        for item in (baseline, candidate):
            item["cost_assumptions"] = item["cost_assumptions"] | {
                "rate_source": "fixture rate"
            }
    payload = {
        "objective": "maximize_throughput",
        "constraints": {
            "max_p95_latency_ms": 600,
            "min_quality_accuracy": 0.8,
            "max_error_rate": 0.02,
            "allow_synthetic_quality_evidence": True,
        },
        "candidates": [
            {
                "candidate_id": "candidate",
                "model_name": candidate["model"],
                "model_revision": candidate["model_revision"]
                if compare_models
                else None,
                "concurrency": 1 if compare_models else 4,
                "p95_latency_ms": median(t["client_p95_ms"] for t in trials),
                "p95_latency_provenance": "measured",
                "throughput_requests_per_second": median(
                    t["requests_per_second"] for t in trials
                ),
                "throughput_provenance": "measured",
                "success_rate": 1,
                "reliability_provenance": "measured",
                "quality_accuracy": 1,
                "quality_macro_f1": 1,
                "quality_sample_count": 6,
                "quality_dataset_id": report["dataset_sha256"],
                "quality_dataset_provenance": "synthetic",
                "quality_metric_provenance": "measured",
            }
        ],
        "task_comparison": {
            "baseline": baseline,
            "candidate": candidate,
            "compare_models": compare_models,
            "candidate_id": "candidate",
            "limits": {
                "min_task_accuracy": 0.8,
                "max_p95_ms": 600,
                "max_error_rate": 0.02,
                "min_cost_reduction": 0.1,
                "allow_synthetic": True,
            },
        },
    }
    database = str(tmp_path / "checkpoint.sqlite3")
    first = AgentWorkflowService(database)
    monkeypatch.setattr(agent_service, "agent_workflow_service", first)
    try:
        with TestClient(app) as client:
            response = client.post("/v1/agents/optimization/assess", json=payload)
            assert response.status_code == 200, response.text
            paused = response.json()
            assert paused["status"] == "awaiting_approval"
            assert (
                paused["benchmark_review"]["task_comparison"]["recommendation"]
                == "candidate"
            )
            first.close()
            restarted = AgentWorkflowService(database)
            monkeypatch.setattr(agent_service, "agent_workflow_service", restarted)
            try:
                decision = {
                    "approval_token": paused["approval_token"],
                    "decision": {"approved": True, "reviewer": "test"},
                }
                path = f"/v1/agents/optimization/{paused['thread_id']}/approval"
                approved = client.post(path, json=decision)
                assert approved.status_code == 200, approved.text
                assert (
                    approved.json()["policy_status"] == "approved_for_future_execution"
                )
                assert approved.json()["execution_performed"] is False
                assert client.post(path, json=decision).json() == approved.json()
            finally:
                restarted.close()
    finally:
        first.close()
