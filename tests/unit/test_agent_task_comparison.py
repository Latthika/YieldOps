import json
from pathlib import Path

import pytest

from yieldops.agents.benchmark_tools import TaskComparisonToolRequest
from yieldops.agents.schemas import (
    CandidateEvidence,
    InfrastructureSignals,
    OptimizationConstraints,
    OptimizationObjective,
)
from yieldops.agents.workflow import build_agent_graph, initial_state
from yieldops.optimizer.task_comparison import compare_task_reports

ROOT = Path(__file__).resolve().parents[2]


def test_task_comparison_blocks_unsupported_candidate():
    payload = json.loads(
        (ROOT / "experiments/results/mlx_task_decision_sweep.json").read_text()
    )
    baseline = payload | {"results": [payload["results"][0]]}
    candidate = payload | {"results": [payload["results"][2]]}
    request = TaskComparisonToolRequest.model_validate(
        {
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
        }
    )
    evidence = CandidateEvidence(
        candidate_id="candidate",
        model_name=payload["model"],
        concurrency=4,
        p95_latency_ms=100,
        p95_latency_provenance="measured",
        throughput_requests_per_second=10,
        throughput_provenance="measured",
        success_rate=1,
        reliability_provenance="measured",
        quality_accuracy=1,
        quality_macro_f1=1,
        quality_sample_count=6,
        quality_dataset_id=payload["dataset_sha256"],
        quality_dataset_provenance="synthetic",
        quality_metric_provenance="measured",
    )
    state = initial_state(
        telemetry_records=[],
        infrastructure=InfrastructureSignals(),
        candidates=[evidence],
        constraints=OptimizationConstraints(
            max_p95_latency_ms=600,
            min_quality_accuracy=0.8,
            max_error_rate=0.02,
            allow_synthetic_quality_evidence=True,
        ),
        objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
        task_comparison=request,
    )
    result = build_agent_graph().invoke(state, {"configurable": {"thread_id": "test"}})
    assert result["policy_status"] == "blocked_evidence_review_failed"
    assert result["benchmark_review"]["task_comparison"]["recommendation"] is None
    assert result["execution_performed"] is False


@pytest.mark.parametrize("compare_models", [False, True])
def test_task_comparison_allows_matching_evidence_to_pause_for_review(compare_models):
    payload = json.loads(
        (ROOT / "experiments/results/mlx_task_decision_sweep.json").read_text()
    )
    payload["cost_assumptions"]["hourly_usd"] = 1
    for level in payload["results"]:
        for trial in level["trials"]:
            trial["correct_tasks"] = trial["requests"]
            for group in trial["tasks"].values():
                group["correct"] = group["count"]
            trial["elapsed_seconds"] = 10 if level["concurrency"] == 1 else 5
    request = TaskComparisonToolRequest.model_validate(
        {
            "baseline": payload | {"results": [payload["results"][0]]},
            "candidate": payload | {"results": [payload["results"][2]]},
            "candidate_id": "candidate",
            "limits": {
                "min_task_accuracy": 0.8,
                "max_p95_ms": 600,
                "max_error_rate": 0.02,
                "min_cost_reduction": 0.1,
                "allow_synthetic": True,
            },
        }
    )
    if compare_models:
        environment = {
            "hardware": "fixture-device",
            "serving_engine": "fixture-engine",
            "allocation": "one-device",
        }
        request.compare_models = True
        request.baseline.environment = environment.copy()
        request.candidate.environment = environment.copy()
        request.candidate.model = "candidate-model"
        request.candidate.model_revision = "candidate-revision"
        request.candidate.results[0]["concurrency"] = 1
        for trial in request.candidate.results[0]["trials"]:
            trial["concurrency"] = 1
        request.baseline.cost_assumptions["rate_source"] = "fixture rate"
        request.candidate.cost_assumptions["rate_source"] = "fixture rate"
    comparison = compare_task_reports(
        request.baseline,
        request.candidate,
        request.limits,
        compare_models=compare_models,
    )
    metrics = comparison["candidate"]
    evidence = CandidateEvidence(
        candidate_id="candidate",
        model_name=request.candidate.model,
        model_revision=request.candidate.model_revision if compare_models else None,
        concurrency=metrics["concurrency"],
        p95_latency_ms=metrics["median_p95_ms"],
        p95_latency_provenance="measured",
        throughput_requests_per_second=metrics["median_requests_per_second"],
        throughput_provenance="measured",
        success_rate=1,
        reliability_provenance="measured",
        quality_accuracy=1,
        quality_macro_f1=1,
        quality_sample_count=6,
        quality_dataset_id=payload["dataset_sha256"],
        quality_dataset_provenance="synthetic",
        quality_metric_provenance="measured",
    )
    state = initial_state(
        telemetry_records=[],
        infrastructure=InfrastructureSignals(),
        candidates=[evidence],
        constraints=OptimizationConstraints(
            max_p95_latency_ms=600,
            min_quality_accuracy=0.8,
            max_error_rate=0.02,
            allow_synthetic_quality_evidence=True,
        ),
        objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
        task_comparison=request,
    )
    result = build_agent_graph().invoke(
        state, {"configurable": {"thread_id": "positive"}}
    )
    assert result["__interrupt__"]
    assert result["benchmark_review"]["verified"] is True
    assert result["execution_performed"] is False
    if compare_models:
        evidence.model_revision = "incorrect-revision"
        state["candidates"] = [evidence.model_dump(mode="json")]
        rejected = build_agent_graph().invoke(
            state, {"configurable": {"thread_id": "wrong-revision"}}
        )
        assert rejected["policy_status"] == "blocked_evidence_review_failed"
