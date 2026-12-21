"""Paired uncertainty and confidence diagnostics for intent classification."""

import random
from collections import Counter

from yieldops.evaluation.quality_routing import Outcome, summarize


def quality_intervals(
    truth: list[str],
    predictions: dict[str, list[str | None]],
    labels: tuple[str, ...],
    *,
    seed: int,
    replicates: int = 2000,
) -> dict:
    """Ordinary paired example bootstrap, using identical draws for all policies."""
    n = len(truth)
    if not n or replicates < 2 or any(len(p) != n for p in predictions.values()):
        raise ValueError(
            "aligned nonempty predictions and bootstrap replicates required"
        )
    rng = random.Random(seed)
    allowed = set(labels)

    def scores(indices: list[int], guesses: list) -> tuple[float, float]:
        actual = Counter(truth[i] for i in indices)
        predicted = Counter(guesses[i] for i in indices if guesses[i] in allowed)
        correct = Counter(truth[i] for i in indices if guesses[i] == truth[i])
        f1 = sum(
            2 * correct[k] / (actual[k] + predicted[k])
            if actual[k] + predicted[k]
            else 0
            for k in labels
        ) / len(labels)
        return sum(correct.values()) / n, f1

    draws = {name: [[], []] for name in predictions}
    differences = {(a, b): [[], []] for a in predictions for b in predictions if a < b}
    for _ in range(replicates):
        indices = [rng.randrange(n) for _ in range(n)]
        values = {
            name: scores(indices, guesses) for name, guesses in predictions.items()
        }
        for name, (accuracy, f1) in values.items():
            draws[name][0].append(accuracy)
            draws[name][1].append(f1)
        for (a, b), result in differences.items():
            for j in (0, 1):
                result[j].append(values[a][j] - values[b][j])

    def interval(values: list[float]) -> list[float]:
        values.sort()
        return [
            values[int(0.025 * (replicates - 1))],
            values[int(0.975 * (replicates - 1))],
        ]

    return {
        "method": "paired ordinary example bootstrap percentile 95%",
        "replicates": replicates,
        "seed": seed,
        "policies": {
            name: {"accuracy": interval(v[0]), "macro_f1": interval(v[1])}
            for name, v in draws.items()
        },
        "differences": {
            f"{a} minus {b}": {"accuracy": interval(v[0]), "macro_f1": interval(v[1])}
            for (a, b), v in differences.items()
        },
    }


def calibration(
    truth: list[str],
    predictions: list[str | None],
    confidence: list[float],
    bins: int = 10,
) -> dict:
    """Describe top-label confidence against correctness without fitting on test."""
    if not truth or len(truth) != len(predictions) or len(truth) != len(confidence):
        raise ValueError("aligned nonempty observations required")
    if bins < 1 or any(not 0 <= c <= 1 for c in confidence):
        raise ValueError("invalid confidence or bins")
    correct = [a == b for a, b in zip(truth, predictions, strict=True)]
    groups = []
    for j in range(bins):
        indices = [
            i for i, c in enumerate(confidence) if min(int(c * bins), bins - 1) == j
        ]
        if indices:
            accuracy = sum(correct[i] for i in indices) / len(indices)
            mean = sum(confidence[i] for i in indices) / len(indices)
            groups.append(
                {
                    "lower": j / bins,
                    "upper": (j + 1) / bins,
                    "count": len(indices),
                    "accuracy": accuracy,
                    "mean_confidence": mean,
                }
            )
    risk = []
    for threshold in (0, 0.3, 0.5, 0.7, 0.9, 1):
        selected = [i for i, c in enumerate(confidence) if c >= threshold]
        risk.append(
            {
                "threshold": threshold,
                "coverage": len(selected) / len(truth),
                "risk": 1 - sum(correct[i] for i in selected) / len(selected)
                if selected
                else None,
            }
        )
    return {
        "count": len(truth),
        "bins": groups,
        "ece": sum(
            g["count"] * abs(g["accuracy"] - g["mean_confidence"]) for g in groups
        )
        / len(truth),
        "correctness_brier": sum(
            (c - int(y)) ** 2 for c, y in zip(confidence, correct, strict=True)
        )
        / len(truth),
        "risk_coverage": risk,
        "interpretation": "descriptive top-label calibration; small samples are noisy",
    }


def policy_metrics(
    truth: list[str], outcomes: list[Outcome], labels: tuple[str, ...]
) -> dict:
    from yieldops.evaluation.quality_report import compact_metrics

    return compact_metrics(summarize(truth, outcomes, labels))
