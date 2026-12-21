"""Analyze completed study artifacts without making provider requests."""

import json
import os

from scripts.quality_live import ROOT, STATE, fingerprint
from scripts.quality_live_analysis import analyze, classical_predictions
from yieldops.evaluation.banking77 import digest, protocol
from yieldops.evaluation.quality_live import prepare


def main() -> None:
    os.umask(0o077)
    config = protocol()
    samples, _, labels, _ = prepare(config, ROOT / ".cache/banking77")
    frozen = json.loads((STATE / "policy.json").read_text())
    if frozen["fingerprint"] != fingerprint():
        raise SystemExit("Frozen study fingerprint changed.")
    dev_bytes = (STATE / "development.json").read_bytes()
    if digest(dev_bytes) != frozen["development_sha256"]:
        raise SystemExit("Development evidence changed.")
    local_dev = json.loads(
        (ROOT / "experiments/quality_v03/results/dev_qwen05b.json").read_text()
    )
    qwen_dev = {
        r["id"]: {
            "label": r["prediction"],
            "latency_ms": r["latency_ms"],
            "failed": r["failed"],
        }
        for r in local_dev["paired_outcomes"]
    }
    reports = {}
    for split in ("development", "heldout"):
        cloud = json.loads((STATE / f"{split}.json").read_text())["outcomes"]
        classical = (
            frozen["classical"]
            if split == "development"
            else classical_predictions(
                config, samples, ROOT / ".cache/banking77", split
            )
        )
        local = (
            qwen_dev
            if split == "development"
            else json.loads((STATE / "heldout-qwen.json").read_text())
        )
        reports[split] = analyze(
            split,
            samples,
            labels,
            classical,
            cloud,
            local,
            frozen["selected_threshold"],
            config,
        )
        if not frozen["development_feasible"]:
            reports[split]["adaptive_recommendation"] = None
            reports[split]["recommendation_note"] = (
                "No development policy passed gates; threshold 1.0 is diagnostic only."
            )
    out = STATE / "report.json"
    with out.open("x") as handle:
        json.dump(reports, handle, indent=2)
        handle.write("\n")
    print(f"Private report written to {out}. Review before sharing.")


if __name__ == "__main__":
    main()
