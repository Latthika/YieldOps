from pathlib import Path

import pytest
from pydantic import ValidationError

from yieldops.agents.benchmark_tools import BenchmarkToolRequest, run_benchmark_tool
from yieldops.agents.schemas import (
    CandidateEvidence,
    InfrastructureSignals,
    OptimizationConstraints,
    OptimizationObjective,
)
from yieldops.agents.workflow import build_agent_graph, initial_state
from yieldops.optimizer.routing import RoutingStudy

ROOT = Path(__file__).resolve().parents[2]


def test_allowlisted_benchmark_requires_synthetic_opt_in():
    study = RoutingStudy.model_validate_json(
        (ROOT / "experiments/configs/synthetic_routing.json").read_text()
    )
    request = BenchmarkToolRequest(
        tool="routing_policy_evaluation",
        study=study,
        candidate_id_by_policy={"threshold": "candidate-a"},
    )
    assert run_benchmark_tool(request).status == "rejected"
    result = run_benchmark_tool(request.model_copy(update={"allow_synthetic": True}))
    assert result.status == "completed"
    assert result.report["selected_policy"] == "threshold"
    assert result.infrastructure_changed is False


def test_unknown_tool_rejected():
    with pytest.raises(ValidationError):
        BenchmarkToolRequest.model_validate({"tool": "shell", "study": {}})


def test_graph_requires_agreement_with_benchmark_tool():
    study = RoutingStudy.model_validate_json(
        (ROOT / "experiments/configs/synthetic_routing.json").read_text()
    )
    candidate = CandidateEvidence(
        candidate_id="candidate-a",
        model_name="fixture",
        concurrency=1,
        p95_latency_ms=100,
        p95_latency_provenance="measured",
        throughput_requests_per_second=5,
        throughput_provenance="measured",
        success_rate=1,
        reliability_provenance="measured",
        quality_accuracy=1,
        quality_macro_f1=1,
        quality_sample_count=40,
        quality_dataset_id="fixture",
        quality_dataset_provenance="synthetic",
        quality_metric_provenance="measured",
    )
    for mapped, expected in (
        ("candidate-a", "pending"),
        ("different", "blocked_evidence_review_failed"),
    ):
        request = BenchmarkToolRequest(
            tool="routing_policy_evaluation",
            study=study,
            allow_synthetic=True,
            candidate_id_by_policy={"threshold": mapped},
        )
        state = initial_state(
            telemetry_records=[],
            infrastructure=InfrastructureSignals(),
            candidates=[candidate],
            constraints=OptimizationConstraints(
                max_p95_latency_ms=200,
                min_quality_accuracy=0.8,
                max_error_rate=0.02,
                allow_synthetic_quality_evidence=True,
            ),
            objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
            benchmark_tool=request,
        )
        result = build_agent_graph().invoke(
            state, {"configurable": {"thread_id": mapped}}
        )
        assert result["policy_status"] == expected
        assert result["execution_performed"] is False
