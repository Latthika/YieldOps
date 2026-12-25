"""Render private development-only campaign files without provider or test access."""

import argparse
import json
import os
from pathlib import Path

from scripts.run_b1_offline import prepare_development, write_json
from yieldops.evaluation.b1_campaign import draft
from yieldops.evaluation.banking77 import ROOT, digest, protocol


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--historical-outcomes", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.is_relative_to(ROOT):
        raise SystemExit("Use a private directory outside the worktree")
    os.umask(0o077)
    out.mkdir(mode=0o700)
    train, dev = prepare_development(args.cache)
    outcomes = json.loads(args.historical_outcomes.read_bytes())["outcomes"]
    preflight = json.loads(
        (ROOT / "experiments/quality_v03/results/live_preflight.json").read_bytes()
    )
    ids = list(outcomes)
    if (
        len(ids) != 77
        or digest("\n".join(ids).encode())
        != preflight["sample_fingerprints"]["heldout"]
    ):
        raise ValueError(
            "historical exclusion IDs do not match ordered sample fingerprint"
        )
    for n in (3, 2):
        envelope, requests = draft(train, dev, protocol(), ids, n)
        write_json(out / f"draft-{n}.json", envelope)
        write_json(out / f"prompts-{n}.json", requests)
        print(n, envelope["fingerprint"], envelope["manifest"]["budget"])


if __name__ == "__main__":
    main()
