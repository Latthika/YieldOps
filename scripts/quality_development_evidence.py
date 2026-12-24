"""Summarize existing matched development evidence without provider calls."""

import json
from pathlib import Path

from yieldops.evaluation.banking77 import protocol
from yieldops.evaluation.quality_statistics import quality_intervals

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "experiments/quality_v03/results"


def main() -> None:
    output = RESULTS / "dev_matched_evidence.json"
    if output.exists() or output.is_symlink():
        raise SystemExit(f"Refusing to overwrite existing result: {output}")

    config = protocol()
    classical = json.loads((RESULTS / "dev_classical.json").read_text())
    local = json.loads((RESULTS / "dev_qwen05b.json").read_text())
    a = {r["id"]: r for r in classical["E1_paired_development"]}
    b = {r["id"]: r for r in local["paired_outcomes"]}
    if not a or a.keys() != b.keys() or any(a[k]["truth"] != b[k]["truth"] for k in a):
        raise ValueError("unmatched evidence")
    ids = sorted(a)
    truth = [a[k]["truth"] for k in ids]
    labels = tuple(sorted(set(truth)))
    predictions = {
        "classical": [a[k]["prediction"] for k in ids],
        "qwen": [None if b[k]["failed"] else b[k]["prediction"] for k in ids],
    }
    examples = {}
    for k in ids:
        correct_a = a[k]["prediction"] == a[k]["truth"]
        correct_b = not b[k]["failed"] and b[k]["prediction"] == b[k]["truth"]
        group = (
            "both_correct"
            if correct_a and correct_b
            else "classical_only"
            if correct_a
            else "qwen_only"
            if correct_b
            else "both_wrong"
        )
        examples.setdefault(group, []).append(
            {
                "id": k,
                "truth": a[k]["truth"],
                "classical": a[k]["prediction"],
                "qwen": b[k]["prediction"],
                "qwen_failed": b[k]["failed"],
            }
        )
    report = {
        "split": "balanced development only",
        "sample_count": len(ids),
        "bootstrap": quality_intervals(
            truth,
            predictions,
            labels,
            seed=config["seed"],
            replicates=config["uncertainty"]["replicates"],
        ),
        "outcome_group_counts": {k: len(v) for k, v in examples.items()},
        "representative_disagreements": {
            k: v[:3] for k, v in examples.items() if k != "both_correct"
        },
        "cloud_results": "pending",
        "heldout_results": "unscored",
        "note": "Examples are label disagreements with hashed IDs; raw text remains in the licensed local dataset.",
    }
    with output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["outcome_group_counts"], indent=2))


if __name__ == "__main__":
    main()
