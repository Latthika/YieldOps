"""Guarded B2 prediction and reporting entry point."""

import argparse
import json
import os
from pathlib import Path

from scripts.run_b1_offline import write_json
from yieldops.evaluation import b2_statistics
from yieldops.evaluation.b1_campaign import anthropic_provider
from yieldops.evaluation.b2_protocol import ROOT, execute_approved, materialize
from yieldops.evaluation.b2_report import build_report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "protocol",
        "data-approval",
        "statistics-spec",
        "cache",
        "plan",
        "spending-approval",
        "output",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--resume-approval", type=Path)
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()

    def load(path):
        return json.loads(path.read_bytes())

    if args.output.resolve().is_relative_to(ROOT) or args.output.exists():
        raise SystemExit("use a new private report path outside the worktree")
    os.umask(0o077)
    protocol, plan = load(args.protocol), load(args.plan)
    rebuilt, prompts, population, training = materialize(
        protocol,
        load(args.data_approval),
        args.cache,
        args.statistics_spec,
        include_population=True,
    )
    if rebuilt != plan:
        raise SystemExit("materialized plan differs from reviewed plan")
    ledger = Path(protocol["manifest"]["execution"]["ledger"])

    def provider(cap):
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("Anthropic credential unavailable")
        return anthropic_provider(key, cap)

    if not args.report_only:
        execute_approved(
            protocol,
            plan,
            prompts,
            load(args.spending_approval),
            ledger,
            provider,
            statistics_spec=args.statistics_spec,
            approved_scorer_path=Path(b2_statistics.__file__),
            resume=load(args.resume_approval) if args.resume_approval else None,
        )
    from yieldops.evaluation.b2_protocol import exclusive_campaign

    with exclusive_campaign(ledger):
        write_json(
            args.output, build_report(protocol, plan, ledger, population, training)
        )


if __name__ == "__main__":
    main()
