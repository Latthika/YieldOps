"""Materialize approved B2 data and requests privately, with no provider calls."""

import argparse
import json
import os
from pathlib import Path

from scripts.run_b1_offline import write_json
from yieldops.evaluation.b2_protocol import ROOT, materialize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("protocol", "approval", "statistics-spec", "cache", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        raise SystemExit("use a new private output directory outside the worktree")
    plan, prompts = materialize(
        json.loads(args.protocol.read_bytes()),
        json.loads(args.approval.read_bytes()),
        args.cache,
        args.statistics_spec,
    )
    os.umask(0o077)
    output.mkdir(mode=0o700)
    write_json(output / "plan.json", plan)
    write_json(output / "prompts.json", prompts)
    print(plan["fingerprint"], plan["manifest"]["budget"]["reservation_usd"])


if __name__ == "__main__":
    main()
