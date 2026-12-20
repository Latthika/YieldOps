"""Run the bounded local classification benchmark and save an aggregate report."""

import argparse
import json
import re
from pathlib import Path

from yieldops.agents.local_benchmark import LocalBenchmarkRequest, run_local_benchmark


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-revision", required=True)
    parser.add_argument(
        "--environment",
        required=True,
        help="Non-sensitive hardware and engine description",
    )
    parser.add_argument("--repetitions", type=int, choices=range(1, 4), default=1)
    parser.add_argument("--concurrency", type=int, choices=(1, 2), default=1)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}", args.model_revision):
        parser.error("model revision must be a 40-character lowercase commit hash")
    if not args.environment.strip() or len(args.environment) > 160:
        parser.error("environment must contain 1–160 non-sensitive characters")
    if args.output.exists():
        parser.error("output already exists")
    result = run_local_benchmark(
        LocalBenchmarkRequest(
            repetitions=args.repetitions, concurrency=args.concurrency
        )
    )
    if result["status"] != "completed":
        parser.error("local benchmark configuration was rejected")
    result["model_revision"] = args.model_revision
    result["environment"] = args.environment
    result["metadata_provenance"] = (
        "operator-declared; revision and environment not independently verified"
    )
    result["agent_policy_status"] = "not_evaluated"
    with args.output.open("x") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")


if __name__ == "__main__":
    main()
