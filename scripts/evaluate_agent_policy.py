"""Evaluate the agent workflow against synthetic policy fixtures."""

import argparse
import json
from pathlib import Path

from yieldops.agents.schemas import (
    ApprovalDecision,
    CandidateEvidence,
    InfrastructureSignals,
    OptimizationConstraints,
    OptimizationObjective,
)
from yieldops.agents.service import AgentWorkflowService


def evaluate() -> dict[str, object]:
    """Exercise policy transitions without changing infrastructure."""
    base = {
        "candidate_id": "fixture",
        "model_name": "fixture-model",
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
        "quality_dataset_id": "fixture",
        "quality_dataset_provenance": "representative",
        "quality_metric_provenance": "measured",
    }
    cases = [
        ("approve", {}, True, "approved_for_future_execution"),
        ("reject", {}, False, "rejected"),
        ("latency", {"p95_latency_ms": 300}, None, "blocked_no_feasible_candidate"),
        ("quality", {"quality_accuracy": 0.5}, None, "blocked_no_feasible_candidate"),
        (
            "synthetic_quality",
            {"quality_dataset_provenance": "synthetic"},
            None,
            "blocked_no_feasible_candidate",
        ),
    ]
    results = []
    service = AgentWorkflowService()
    try:
        for name, changes, decision, expected in cases:
            started = service.start(
                telemetry_records=[],
                infrastructure=InfrastructureSignals(),
                candidates=[CandidateEvidence.model_validate(base | changes)],
                constraints=OptimizationConstraints(
                    max_p95_latency_ms=200,
                    min_quality_accuracy=0.8,
                    max_error_rate=0.02,
                ),
                objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
            )
            final = started
            if decision is not None:
                if started["status"] != "awaiting_approval":
                    raise RuntimeError("expected an approval pause")
                final = service.approve(
                    started["thread_id"],
                    started["approval_token"],
                    ApprovalDecision(approved=decision, reviewer="fixture-reviewer"),
                )
            results.append(
                {
                    "case": name,
                    "expected": expected,
                    "actual": final["policy_status"],
                    "passed": final["policy_status"] == expected
                    and not final["execution_performed"],
                }
            )
    finally:
        service.close()
    return {
        "fixture_provenance": "synthetic",
        "note": "Evidence provenance fields are test inputs and do not describe measured benchmarks.",
        "case_count": len(results),
        "passed_count": sum(result["passed"] for result in results),
        "cases": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate()
    content = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        with args.output.open("x") as output:
            output.write(content)
    else:
        print(content, end="")
    if report["passed_count"] != report["case_count"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
