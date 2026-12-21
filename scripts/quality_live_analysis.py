"""Classical predictions and paired replay analysis. No provider calls."""

import time
from pathlib import Path

from yieldops.evaluation.banking77 import (
    development_split,
    digest,
    normalize,
    read_verified,
)
from yieldops.evaluation.quality_live import paired
from yieldops.evaluation.quality_routing import Outcome
from yieldops.evaluation.quality_statistics import calibration


def classical_predictions(config: dict, samples: dict, cache: Path, split: str) -> dict:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.isotonic import IsotonicRegression
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    rows = read_verified("train", cache, config)
    train, dev = development_split(rows, config["seed"])
    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=40000),
        LogisticRegression(C=4, max_iter=400, random_state=config["seed"]),
    )
    model.fit([r["text"] for r in train], [r["category"] for r in train])
    selected = {digest(normalize(r["text"]).encode()) for r in samples["development"]}
    # Fit a correctness calibrator on development examples outside the paired sample.
    calibration_rows = [
        r for r in dev if digest(normalize(r["text"]).encode()) not in selected
    ]
    probs = model.predict_proba([r["text"] for r in calibration_rows])
    predictions = model.classes_[probs.argmax(axis=1)]
    correct = [
        int(p == r["category"])
        for p, r in zip(predictions, calibration_rows, strict=True)
    ]
    calibrator = IsotonicRegression(out_of_bounds="clip").fit(
        probs.max(axis=1), correct
    )
    result = {}
    for row in samples[split]:
        key = digest(normalize(row["text"]).encode())
        start = time.perf_counter()
        p = model.predict_proba([row["text"]])[0]
        elapsed = (time.perf_counter() - start) * 1000
        label = str(model.classes_[p.argmax()])
        raw = float(p.max())
        calibrated = float(calibrator.predict([raw])[0])
        result[key] = {
            "outcome": {"label": label, "latency_ms": elapsed},
            "confidence": calibrated,
            "raw_confidence": raw,
        }
    return result


def calibration_report(rows: list[dict], classical: dict) -> dict:
    keys = [digest(normalize(r["text"]).encode()) for r in rows]
    truth = [r["category"] for r in rows]
    predictions = [classical[k]["outcome"]["label"] for k in keys]
    return {
        name: calibration(truth, predictions, [classical[k][field] for k in keys])
        for name, field in (("raw", "raw_confidence"), ("isotonic", "confidence"))
    }


def analyze(
    split: str,
    samples: dict,
    labels: tuple,
    classical: dict,
    cloud: dict,
    local: dict,
    threshold: float | None,
    config: dict,
) -> dict:
    from yieldops.evaluation.quality_routing import route
    from yieldops.evaluation.quality_statistics import policy_metrics, quality_intervals
    from yieldops.optimizer.routing import RoutingStudy, evaluate_routing

    pairs = paired(samples[split], classical, cloud)
    truth = [e.truth for e in pairs]
    ids = [e.id for e in pairs]
    local_outputs = [Outcome(**local[k]) for k in ids]
    policies = {
        "classical": [e.local for e in pairs],
        "qwen": local_outputs,
        "cloud": [e.cloud for e in pairs],
    }
    fallback = None
    optimizer = None
    if threshold is not None:
        policies["adaptive"], fallback = route(pairs, threshold, labels)
        # Existing optimizer receives the same routing decisions and token rates.
        tasks = []
        for e in pairs:
            use_cloud = (
                e.local.failed
                or e.local.label not in labels
                or e.confidence < threshold
            )
            tasks.append(
                {
                    "task_id": e.id,
                    "difficulty": float(use_cloud),
                    "outcomes": {
                        "classical": {
                            "input_tokens": 0,
                            "output_tokens": 0,
                            "correct": not e.local.failed and e.local.label == e.truth,
                            "latency_ms": max(e.local.latency_ms, 0.000001),
                        },
                        "cloud": {
                            "input_tokens": e.cloud.input_tokens or 0,
                            "output_tokens": e.cloud.output_tokens or 0,
                            "correct": not e.cloud.failed and e.cloud.label == e.truth,
                            "latency_ms": max(e.cloud.latency_ms, 0.000001),
                        },
                    },
                }
            )
        optimizer = evaluate_routing(
            RoutingStudy.model_validate(
                {
                    "provenance": "measured",
                    "cheap_model": "classical",
                    "strong_model": "cloud",
                    "difficulty_threshold": 0.5,
                    "min_accuracy": config["routing"]["min_accuracy"],
                    "max_p95_latency_ms": config["routing"]["max_p95_latency_ms"],
                    "rate_card": {
                        "rates_by_model": {
                            "classical": {
                                "input_usd_per_1k_tokens": 0,
                                "output_usd_per_1k_tokens": 0,
                            },
                            "cloud": {
                                "input_usd_per_1k_tokens": 0.001,
                                "output_usd_per_1k_tokens": 0.005,
                            },
                        }
                    },
                    "tasks": tasks,
                }
            )
        )
    metrics = {
        name: policy_metrics(truth, outcomes, labels)
        for name, outcomes in policies.items()
    }
    r = config["routing"]
    cloud_accuracy = metrics["cloud"]["accuracy"]
    adaptive = metrics.get("adaptive")
    feasible = adaptive is not None and (
        adaptive["accuracy"] >= r["min_accuracy"]
        and adaptive["accuracy"] >= cloud_accuracy - r["max_accuracy_loss_vs_cloud"]
        and adaptive["failure_rate"] <= r["max_failure_rate"]
        and adaptive["p95_latency_ms"] <= r["max_p95_latency_ms"]
        and adaptive["estimated_cloud_cost_usd"]
        < metrics["cloud"]["estimated_cloud_cost_usd"]
    )
    if optimizer is not None and not feasible:
        optimizer["selected_policy"] = None
        optimizer["study_recommendation_withheld"] = True
    predictions = {
        name: [None if o.failed else o.label for o in outcomes]
        for name, outcomes in policies.items()
    }
    return {
        "split": split,
        "metrics": metrics,
        "fallback_rate": fallback,
        "confidence_calibration": calibration_report(samples[split], classical),
        "bootstrap": quality_intervals(
            truth,
            predictions,
            labels,
            seed=config["seed"],
            replicates=config["uncertainty"]["replicates"],
        ),
        "optimizer": optimizer,
        "adaptive_recommendation": "adaptive" if feasible else None,
        "routing_provenance": "offline replay of paired measurements; not measured end-to-end routing",
        "local_hardware_energy_cost": "unmeasured",
        "disagreements": [
            {
                "id": e.id,
                "truth": e.truth,
                "classical": e.local.label,
                "qwen": local_outcome.label,
                "cloud": e.cloud.label,
                "adaptive": policies["adaptive"][i].label if adaptive else None,
                "cloud_failed": e.cloud.failed,
            }
            for i, (e, local_outcome) in enumerate(
                zip(pairs, local_outputs, strict=True)
            )
            if len({e.local.label, local_outcome.label, e.cloud.label}) > 1
            or e.cloud.failed
        ],
    }
