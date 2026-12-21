"""Development-only calibration diagnostics. Never opens the official test."""

import json

from scripts.quality_live import ROOT
from scripts.quality_live_analysis import calibration_report, classical_predictions
from yieldops.evaluation.banking77 import (
    development_split,
    protocol,
    read_verified,
    stratified_sample,
)


def main() -> None:
    config = protocol()
    cache = ROOT / ".cache/banking77"
    train, dev = development_split(
        read_verified("train", cache, config), config["seed"]
    )
    samples = {"development": stratified_sample(dev, config["seed"], 1)}
    classical = classical_predictions(config, samples, cache, "development")
    report = calibration_report(samples["development"], classical)
    report["provenance"] = (
        "development balanced sample; isotonic fitted on other development rows"
    )
    path = ROOT / "experiments/quality_v03/results/dev_calibration.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                name: {k: report[name][k] for k in ("ece", "correctness_brier")}
                for name in ("raw", "isotonic")
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
