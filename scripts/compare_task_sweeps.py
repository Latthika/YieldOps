"""Compare matched task sweeps without changing a serving configuration."""

import argparse
import json
from pathlib import Path

from yieldops.optimizer.task_comparison import (
    TaskLimits,
    TaskReport,
    compare_task_reports,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--baseline-concurrency", type=int, required=True)
    parser.add_argument("--candidate-concurrency", type=int, required=True)
    parser.add_argument("--min-task-accuracy", type=float, required=True)
    parser.add_argument("--max-p95-ms", type=float, required=True)
    parser.add_argument("--max-error-rate", type=float, required=True)
    parser.add_argument("--min-cost-reduction", type=float, required=True)
    parser.add_argument("--allow-synthetic", action="store_true")
    parser.add_argument(
        "--compare-models",
        action="store_true",
        help="Compare distinct models with matched declared serving environments",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists")

    def load(path: Path, concurrency: int) -> TaskReport:
        payload = json.loads(path.read_text())
        matches = [r for r in payload["results"] if r.get("concurrency") == concurrency]
        if len(matches) != 1:
            raise ValueError("expected exactly one matching concurrency level")
        return TaskReport.model_validate(payload | {"results": matches})

    result = compare_task_reports(
        load(args.baseline, args.baseline_concurrency),
        load(args.candidate, args.candidate_concurrency),
        TaskLimits(
            min_task_accuracy=args.min_task_accuracy,
            max_p95_ms=args.max_p95_ms,
            max_error_rate=args.max_error_rate,
            min_cost_reduction=args.min_cost_reduction,
            allow_synthetic=args.allow_synthetic,
        ),
        compare_models=args.compare_models,
    )
    with args.output.open("x") as output:
        output.write(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
