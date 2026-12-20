"""Compare offline routing policies using paired task outcomes."""

import argparse
import json
from pathlib import Path

from yieldops.optimizer.routing import RoutingStudy, evaluate_routing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    study = RoutingStudy.model_validate_json(args.study.read_text())
    result = json.dumps(evaluate_routing(study), indent=2, sort_keys=True) + "\n"
    if args.output:
        with args.output.open("x") as output:
            output.write(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
