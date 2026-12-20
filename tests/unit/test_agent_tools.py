from yieldops.agents.schemas import (
    CandidateEvidence,
    InfrastructureSignals,
    OptimizationConstraints,
    OptimizationObjective,
)
from yieldops.agents.tools import (
    diagnose_infrastructure_tool,
    evaluate_candidates_tool,
    verify_benchmark_evidence_tool,
)
from yieldops.common.schemas import MetricProvenance


def _candidate(candidate_id="c1", **changes):
    values = {
        "candidate_id": candidate_id,
        "model_name": "test-model",
        "concurrency": 2,
        "p95_latency_ms": 120,
        "p95_latency_provenance": "measured",
        "throughput_requests_per_second": 8,
        "throughput_provenance": "measured",
        "success_rate": 0.99,
        "reliability_provenance": "measured",
        "quality_accuracy": 0.9,
        "quality_macro_f1": 0.88,
        "quality_sample_count": 50,
        "quality_dataset_id": "held-out",
        "quality_dataset_provenance": "representative",
        "quality_metric_provenance": "measured",
    }
    values.update(changes)
    return CandidateEvidence.model_validate(values)


def _constraints(**changes):
    values = {
        "max_p95_latency_ms": 200,
        "min_quality_accuracy": 0.8,
        "max_error_rate": 0.02,
    }
    values.update(changes)
    return OptimizationConstraints.model_validate(values)


def test_diagnostic_does_not_invent_missing_gpu_observation():
    findings = diagnose_infrastructure_tool(
        {"request_count": 0}, InfrastructureSignals()
    )
    inventory = next(
        item for item in findings if item["kind"] == "infrastructure_signal_inventory"
    )
    assert inventory["observed"] == {}
    assert "gpu_utilization" in inventory["unavailable"]
    assert any(item["kind"] == "root_cause_unconfirmed" for item in findings)


def test_evaluator_requires_measured_evidence_and_explicit_synthetic_opt_in():
    synthetic = _candidate(quality_dataset_provenance="synthetic")
    result = evaluate_candidates_tool(
        [synthetic], _constraints(), OptimizationObjective.MAXIMIZE_THROUGHPUT
    )
    assert result["selected_candidate"] is None
    assert (
        "synthetic quality evidence is not allowed"
        in result["candidate_results"][0]["rejection_reasons"][0]
    )
    opted_in = evaluate_candidates_tool(
        [synthetic],
        _constraints(allow_synthetic_quality_evidence=True),
        OptimizationObjective.MAXIMIZE_THROUGHPUT,
    )
    assert opted_in["selected_candidate"]["candidate_id"] == "c1"


def test_evaluator_applies_constraints_and_cost_provenance():
    fast = _candidate("fast", throughput_requests_per_second=10)
    fails = _candidate("slow", p95_latency_ms=250)
    chosen = _candidate(
        "cost",
        cost_per_successful_request_usd=0.02,
        cost_provenance=MetricProvenance.ESTIMATED,
    )
    result = evaluate_candidates_tool(
        [fast, fails, chosen], _constraints(), OptimizationObjective.MAXIMIZE_THROUGHPUT
    )
    assert result["selected_candidate"]["candidate_id"] == "fast"
    assert result["candidate_results"][1]["feasible"] is False
    assert result["pareto_front_candidate_ids"]


def test_cost_objective_requires_cost_evidence():
    result = evaluate_candidates_tool(
        [_candidate()], _constraints(), OptimizationObjective.MINIMIZE_COST
    )
    assert result["selected_candidate"] is None


def test_cost_objective_rejects_simulated_cost():
    candidate = _candidate(
        cost_per_successful_request_usd=0.01,
        cost_provenance=MetricProvenance.SIMULATED,
    )
    result = evaluate_candidates_tool(
        [candidate], _constraints(), OptimizationObjective.MINIMIZE_COST
    )
    assert result["selected_candidate"] is None
    assert (
        "cost evidence must be measured or estimated"
        in result["candidate_results"][0]["rejection_reasons"]
    )


def test_gpu_constraints_require_measured_evidence_and_independent_review():
    constraints = _constraints(
        min_gpu_utilization_percent=30, max_gpu_utilization_percent=80
    )
    missing = _candidate()
    simulated = _candidate(
        "simulated", gpu_utilization_percent=50, gpu_utilization_provenance="simulated"
    )
    high = _candidate(
        "high", gpu_utilization_percent=90, gpu_utilization_provenance="measured"
    )
    valid = _candidate(
        "valid", gpu_utilization_percent=50, gpu_utilization_provenance="measured"
    )
    result = evaluate_candidates_tool(
        [missing, simulated, high, valid],
        constraints,
        OptimizationObjective.MAXIMIZE_THROUGHPUT,
    )
    assert result["selected_candidate"]["candidate_id"] == "valid"
    assert [item["feasible"] for item in result["candidate_results"]] == [
        False,
        False,
        False,
        True,
    ]
    assert verify_benchmark_evidence_tool(result)["verified"]
    result["selected_candidate"]["gpu_utilization_provenance"] = "simulated"
    assert not verify_benchmark_evidence_tool(result)["verified"]


def test_independent_reviewer_rejects_cost_objective_without_cost():
    evaluation = evaluate_candidates_tool(
        [_candidate()], _constraints(), OptimizationObjective.MAXIMIZE_THROUGHPUT
    )
    evaluation["objective"] = OptimizationObjective.MINIMIZE_COST.value
    assert verify_benchmark_evidence_tool(evaluation)["verified"] is False
