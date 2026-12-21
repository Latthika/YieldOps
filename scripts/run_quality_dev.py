"""Run E0/E1 on development data only. Never opens the official test file."""

import json
import platform
import time
from pathlib import Path

import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from yieldops.evaluation.banking77 import (
    development_split,
    digest,
    normalize,
    protocol,
    read_verified,
    stratified_sample,
)
from yieldops.evaluation.quality_report import compact_metrics
from yieldops.evaluation.quality_routing import (
    Outcome,
    paired_accuracy_interval,
    summarize,
)

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    config = protocol()
    rows = read_verified("train", ROOT / ".cache/banking77", config)
    train, dev = development_split(rows, config["seed"])
    labels = tuple(sorted({r["category"] for r in train}))
    if len(labels) != config["dataset"]["labels"] or any(
        r["category"] not in labels for r in dev
    ):
        raise ValueError("unexpected label set")
    x, y = [r["text"] for r in train], [r["category"] for r in train]
    texts, truth = [r["text"] for r in dev], [r["category"] for r in dev]
    from collections import Counter

    majority = min(Counter(y), key=lambda label: (-Counter(y)[label], label))
    started = time.perf_counter()
    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=40000),
        LogisticRegression(C=4, max_iter=400, random_state=config["seed"]),
    )
    model.fit(x, y)
    fit_seconds = time.perf_counter() - started
    started = time.perf_counter()
    probabilities = model.predict_proba(texts)
    elapsed = time.perf_counter() - started
    predictions = model.classes_[probabilities.argmax(axis=1)].tolist()
    # Measure sequential single-example calls separately from batch inference.
    latencies = []
    for text in texts:
        tick = time.perf_counter()
        model.predict([text])
        latencies.append((time.perf_counter() - tick) * 1000)
    # Batch average is not a request latency distribution.
    e0 = summarize(truth, [Outcome(majority, 0) for _ in dev], labels)
    e1 = summarize(
        truth,
        [Outcome(p, ms) for p, ms in zip(predictions, latencies, strict=True)],
        labels,
    )
    for metrics in (e0, e1):
        metrics.pop("estimated_cloud_cost_usd")
        metrics.pop("estimated_cloud_cost_per_correct_usd")
    e0.pop("p95_latency_ms")
    interval = paired_accuracy_interval(
        [p == t for p, t in zip(predictions, truth, strict=True)],
        [majority == t for t in truth],
        seed=config["seed"],
        replicates=config["uncertainty"]["replicates"],
    )
    sample_ids = {r["text"] for r in stratified_sample(dev, config["seed"], 1)}
    sample_indices = [i for i, row in enumerate(dev) if row["text"] in sample_ids]
    balanced = summarize(
        [truth[i] for i in sample_indices],
        [Outcome(predictions[i], latencies[i]) for i in sample_indices],
        labels,
    )
    report = {
        "experiment_id": config["experiment_id"],
        "split": "development",
        "dataset_sha256": config["dataset"]["train_sha256"],
        "seed": config["seed"],
        "raw_training_rows": len(rows),
        "train_count": len(train),
        "dev_count": len(dev),
        "labels": len(labels),
        "python": platform.python_version(),
        "sklearn": sklearn.__version__,
        "platform": platform.platform(),
        "fit_seconds": fit_seconds,
        "batch_prediction_seconds": elapsed,
        "timing_note": "E1 P95 measures sequential single-example predict calls after batch prediction; includes Python pipeline overhead. Batch duration is separate.",
        "E1_minus_E0_accuracy_paired_bootstrap_95pct": interval,
        "E0": compact_metrics(e0),
        "E1": compact_metrics(e1),
        "E1_balanced_dev_sample": compact_metrics(balanced),
        "E1_paired_development": [
            {
                "id": digest(normalize(texts[i]).encode()),
                "truth": truth[i],
                "prediction": predictions[i],
                "confidence": float(probabilities[i].max()),
            }
            for i in sample_indices
        ],
        "heldout_evaluated": False,
        "cloud_requests": 0,
    }
    output = ROOT / "experiments/quality_v03/results/dev_classical.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k
                not in ("E0", "E1", "E1_balanced_dev_sample", "E1_paired_development")
            }
            | {
                name: {k: report[name][k] for k in ("accuracy", "macro_f1")}
                for name in ("E0", "E1")
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
