"""Print a vLLM server argument vector for manual review without launching it."""

import argparse
import json
from pathlib import Path

from yieldops.optimizer.vllm_plan import VllmPlanRequest, plan_vllm_candidate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, type=Path)
    args = parser.parse_args()
    request = VllmPlanRequest.model_validate_json(args.request.read_text())
    print(json.dumps(plan_vllm_candidate(request), indent=2))


if __name__ == "__main__":
    main()
