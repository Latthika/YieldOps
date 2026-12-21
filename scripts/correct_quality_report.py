"""Create a post-evaluation reporting amendment from saved evidence. No inference."""

import json

from scripts.quality_live import ROOT, STATE
from yieldops.evaluation.banking77 import digest, normalize, protocol
from yieldops.evaluation.quality_live import prepare
from yieldops.evaluation.quality_reporting import corrected_uncertainty

OUT = ROOT / "experiments/quality_v03/results/live_review_v2.json"
LEGACY = OUT.with_name("live_review_v1.json")


def main() -> None:
    config = protocol()
    samples, _, labels, _ = prepare(config, ROOT / ".cache/banking77")
    original = json.loads(LEGACY.read_text())
    report = {
        "amendment": "Post-evaluation reporting only. Original predictions, point estimates, policy and gates unchanged.",
        "legacy_report_sha256": digest(LEGACY.read_bytes()),
        "legacy_macro_f1_intervals": "Invalidated. Fixed-label averages assign zero to classes absent from bootstrap draws.",
        "experiment_id": original["experiment_id"],
        "selected_threshold": original["selected_threshold"],
        "protocol_fingerprint": original["protocol_fingerprint"],
        "spending": original["spending"],
        "splits": {},
    }
    for split in ("development", "heldout"):
        rows = samples[split]
        ids = [digest(normalize(row["text"]).encode()) for row in rows]
        truth = [row["category"] for row in rows]
        if split == "development":
            classical = {
                row["id"]: row["prediction"]
                for row in json.loads(
                    (
                        ROOT / "experiments/quality_v03/results/dev_classical.json"
                    ).read_text()
                )["E1_paired_development"]
            }
            qwen = {
                r["id"]: r["prediction"] if not r["failed"] else None
                for r in json.loads(
                    (
                        ROOT / "experiments/quality_v03/results/dev_qwen05b.json"
                    ).read_text()
                )["paired_outcomes"]
            }
        else:
            frozen = json.loads((STATE / "policy.json").read_text())
            # The saved full report lists every disagreement. For remaining rows
            # all three predictions agree, so the saved cloud label is classical.
            saved = json.loads((STATE / "report.json").read_text())["heldout"]
            disagreements = {r["id"]: r for r in saved["disagreements"]}
            cloud_saved = json.loads((STATE / "heldout.json").read_text())["outcomes"]
            classical = {
                k: disagreements[k]["classical"] if k in disagreements else v["label"]
                for k, v in cloud_saved.items()
            }
            qwen = {
                k: None if v.get("failed") else v["label"]
                for k, v in json.loads(
                    (STATE / "heldout-qwen.json").read_text()
                ).items()
            }
            if frozen["selected_threshold"] != 0:
                raise ValueError("Expected frozen zero threshold")
        cloud = json.loads((STATE / f"{split}.json").read_text())["outcomes"]
        predictions = {
            "classical": [classical[k] for k in ids],
            "cloud": [None if cloud[k]["failed"] else cloud[k]["label"] for k in ids],
            "qwen": [qwen[k] for k in ids],
        }
        predictions["routing"] = predictions["classical"][:]
        old = original["splits"][split]["metrics"]
        for name, guesses in predictions.items():
            correct = sum(a == b for a, b in zip(truth, guesses, strict=True))
            if (
                correct
                != old["adaptive" if name == "routing" else name]["correct_count"]
            ):
                raise ValueError(
                    "Reconstructed predictions differ from original counts"
                )
        report["splits"][split] = {
            "point_metrics": old,
            "uncertainty": corrected_uncertainty(
                truth,
                predictions,
                seed=config["seed"],
                replicates=config["uncertainty"]["replicates"],
            ),
            "per_class": [
                {
                    "label": label,
                    "support": truth.count(label),
                    "correct": {
                        name: sum(
                            t == label and p == t
                            for t, p in zip(truth, guesses, strict=True)
                        )
                        for name, guesses in predictions.items()
                    },
                }
                for label in labels
            ],
        }
    if OUT.exists():
        raise SystemExit("Preserve existing amendment; remove nothing automatically.")
    OUT.write_text(json.dumps(report, indent=2) + "\n")
    print(OUT)


if __name__ == "__main__":
    main()
