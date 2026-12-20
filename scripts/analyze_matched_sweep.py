"""Analyze matched quality/latency reports without changing infrastructure."""

import argparse
import json
from pathlib import Path

from yieldops.optimizer.matched_sweep import (
    MatchedConstraints,
    MatchedReport,
    evaluate_matched_sweep,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, action="append", required=True)
    parser.add_argument("--min-accuracy", type=float, required=True)
    parser.add_argument("--max-p95-ms", type=float, required=True)
    parser.add_argument("--max-error-rate", type=float, required=True)
    parser.add_argument("--allow-synthetic", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists")
    reports = [MatchedReport.model_validate_json(p.read_text()) for p in args.report]
    constraints = MatchedConstraints(
        min_accuracy=args.min_accuracy,
        max_client_p95_ms=args.max_p95_ms,
        max_error_rate=args.max_error_rate,
        allow_synthetic=args.allow_synthetic,
    )
    result = evaluate_matched_sweep(reports, constraints)
    with args.output.open("x") as output:
        output.write(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
