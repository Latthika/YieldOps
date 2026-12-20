"""Enumerate a bounded set of serving experiments without launching them."""

import argparse
import json
from pathlib import Path

from yieldops.optimizer.serving_grid import ServingGrid, enumerate_serving_candidates


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grid", required=True, type=Path)
    args = parser.parse_args()
    grid = ServingGrid.model_validate_json(args.grid.read_text())
    print(json.dumps(enumerate_serving_candidates(grid), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
