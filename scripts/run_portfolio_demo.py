"""Run a local, isolated demonstration and print aggregate evidence."""

import json

from scripts.evaluate_agent_policy import evaluate as evaluate_policy
from scripts.run_recovery_drill import run_drill
from scripts.verify_prometheus_scrape import ROOT
from yieldops.optimizer.routing import RoutingStudy, evaluate_routing
from yieldops.optimizer.task_comparison import (
    TaskLimits,
    TaskReport,
    compare_task_reports,
)
from yieldops.optimizer.vllm_plan import VllmPlanRequest, plan_vllm_candidate


def review_local_gate() -> dict:
    """Summarize the saved local agent run without starting a model server."""
    result = json.loads(
        (ROOT / "experiments/results/agent_local_gate_verification.json").read_text()
    )
    return {
        "performance_provenance": result["performance_provenance"],
        "dataset_provenance": result["dataset_provenance"],
        "requests": result["request_count"],
        "successful_requests": result["successful_requests"],
        "accuracy": result["quality"]["accuracy"],
        "p95_latency_ms": result["p95_latency_ms"],
        "policy_status": result["agent_policy_status"],
        "execution_performed": result["execution_performed"],
    }


def review_vllm_plan() -> dict:
    request = VllmPlanRequest.model_validate_json(
        (ROOT / "experiments/configs/vllm_candidate_plan.json").read_text()
    )
    return plan_vllm_candidate(request)


def review_saved_benchmark() -> dict:
    """Review measured local trials using illustrative, unapproved limits."""
    payload = json.loads(
        (ROOT / "experiments/results/mlx_task_decision_sweep.json").read_text()
    )
    levels = {level["concurrency"]: level for level in payload["results"]}
    baseline = TaskReport.model_validate(payload | {"results": [levels[1]]})
    candidate = TaskReport.model_validate(payload | {"results": [levels[4]]})
    return compare_task_reports(
        baseline,
        candidate,
        TaskLimits(
            min_task_accuracy=0.8,
            max_p95_ms=600,
            max_error_rate=0.02,
            min_cost_reduction=0.1,
            allow_synthetic=True,
        ),
    )


def main() -> None:
    study = RoutingStudy.model_validate_json(
        (ROOT / "experiments/configs/synthetic_routing.json").read_text()
    )
    routing = evaluate_routing(study)
    policy = evaluate_policy()
    recovery = run_drill()
    benchmark = review_saved_benchmark()
    local_gate = review_local_gate()
    vllm_plan = review_vllm_plan()
    report = {
        "routing": {
            "provenance": routing["outcome_provenance"],
            "task_count": routing["task_count"],
            "selected_policy": routing["selected_policy"],
            "execution_performed": routing["execution_performed"],
        },
        "agent_policy": {
            "fixture_provenance": policy["fixture_provenance"],
            "passed_count": policy["passed_count"],
            "case_count": policy["case_count"],
        },
        "recovery": recovery,
        "saved_local_agent_gate": local_gate,
        "illustrative_vllm_plan": vllm_plan,
        "saved_benchmark_review": {
            "performance_provenance": "measured_local",
            "dataset_provenance": "synthetic",
            "limits_are_illustrative": True,
            "recommendation": benchmark["recommendation"],
            "rejection_reasons": benchmark["rejection_reasons"],
            "baseline": benchmark["baseline"],
            "candidate": benchmark["candidate"],
            "execution_performed": benchmark["execution_performed"],
        },
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    if (
        policy["passed_count"] != policy["case_count"]
        or benchmark["recommendation"] is not None
        or local_gate["execution_performed"]
        or vllm_plan["execution_performed"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
