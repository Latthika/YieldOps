"""Run a local agent assessment using a matched benchmark report."""

import argparse
import json
from pathlib import Path

from yieldops.agents.matched_evidence import candidate_from_matched_payload
from yieldops.agents.schemas import (
    InfrastructureSignals,
    OptimizationConstraints,
    OptimizationObjective,
)
from yieldops.agents.service import AgentWorkflowService


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--min-accuracy", required=True, type=float)
    parser.add_argument("--max-p95-ms", required=True, type=float)
    parser.add_argument("--max-error-rate", required=True, type=float)
    parser.add_argument("--allow-synthetic", action="store_true")
    args = parser.parse_args()
    candidate = candidate_from_matched_payload(
        json.loads(args.report.read_text()), candidate_id="matched-candidate"
    )
    service = AgentWorkflowService()
    try:
        result = service.start(
            telemetry_records=[],
            infrastructure=InfrastructureSignals(),
            candidates=[candidate],
            constraints=OptimizationConstraints(
                min_quality_accuracy=args.min_accuracy,
                max_p95_latency_ms=args.max_p95_ms,
                max_error_rate=args.max_error_rate,
                allow_synthetic_quality_evidence=args.allow_synthetic,
            ),
            objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
        )
        # The approval token grants a capability and must never be printed.
        print(
            json.dumps(
                {
                    "status": result["status"],
                    "policy_status": result["policy_status"],
                    "candidate_evaluation": result["candidate_evaluation"],
                    "execution_performed": result["execution_performed"],
                },
                indent=2,
            )
        )
    finally:
        service.close()


if __name__ == "__main__":
    main()
