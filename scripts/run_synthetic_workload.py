"""Send a reproducible synthetic workload to the running YieldOps API."""

import argparse
import asyncio
import json

from yieldops.workload.generator import run_workload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--requests", type=int, default=20)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument(
        "--pattern", choices=("mixed", "classification", "bursty"), default="mixed"
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--model-name", default="yieldops-simulator")
    parser.add_argument("--max-output-tokens", type=int, default=16)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--top-p", type=float, default=1.0)
    args = parser.parse_args()
    if args.requests < 1 or args.concurrency < 1 or args.max_output_tokens < 1:
        parser.error(
            "--requests, --concurrency, and --max-output-tokens must be positive"
        )
    if not 0 <= args.temperature <= 2 or not 0 < args.top_p <= 1:
        parser.error("--temperature must be in [0, 2] and --top-p in (0, 1]")

    report = asyncio.run(
        run_workload(
            args.base_url,
            args.requests,
            args.concurrency,
            pattern=args.pattern,
            seed=args.seed,
            model_name=args.model_name,
            max_output_tokens=args.max_output_tokens,
            temperature=args.temperature,
            top_p=args.top_p,
        )
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
