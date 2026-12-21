"""Compare E1 and E2 on identical development IDs. No inference is performed."""

import json
from pathlib import Path

from yieldops.evaluation.banking77 import protocol
from yieldops.evaluation.quality_routing import paired_accuracy_interval

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "experiments/quality_v03/results"


def main() -> None:
    classical = json.loads((RESULTS / "dev_classical.json").read_text())
    local = json.loads((RESULTS / "dev_qwen05b.json").read_text())
    if classical["dataset_sha256"] != local["dataset_sha256"]:
        raise ValueError("dataset fingerprint mismatch")
    first = {r["id"]: r for r in classical["E1_paired_development"]}
    second = {r["id"]: r for r in local["paired_outcomes"]}
    if len(first) != 77 or first.keys() != second.keys():
        raise ValueError("paired IDs do not match")
    if any(first[k]["truth"] != second[k]["truth"] for k in first):
        raise ValueError("paired truth mismatch")
    ids = sorted(first)
    a = [first[k]["prediction"] == first[k]["truth"] for k in ids]
    b = [
        second[k]["prediction"] == second[k]["truth"] and not second[k]["failed"]
        for k in ids
    ]
    config = protocol()
    report = {
        "split": "balanced development sample",
        "sample_count": len(ids),
        "E1_accuracy": sum(a) / len(a),
        "E2_accuracy": sum(b) / len(b),
        "E1_minus_E2_paired_bootstrap_95pct": paired_accuracy_interval(
            a, b, seed=config["seed"], replicates=config["uncertainty"]["replicates"]
        ),
        "interpretation": "Exploratory development comparison; one example per class. No held-out inference.",
    }
    (RESULTS / "dev_paired_classical_qwen.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
