"""Paired quality and routing analysis for precomputed, aligned outcomes."""

from __future__ import annotations

import random
from dataclasses import dataclass
from math import ceil

from yieldops.evaluation.classification import classification_metrics


@dataclass(frozen=True)
class Outcome:
    """One attempt. Missing predictions include invalid outputs and failures."""

    label: str | None
    latency_ms: float
    cloud_cost_usd: float = 0.0
    failed: bool = False
    input_tokens: int | None = None
    output_tokens: int | None = None
    ttft_ms: float | None = None
    output_tokens_per_second: float | None = None


@dataclass(frozen=True)
class PairedExample:
    id: str
    truth: str
    local: Outcome
    cloud: Outcome
    confidence: float


def paired_accuracy_interval(
    first: list[bool], second: list[bool], *, seed: int, replicates: int = 2000
) -> tuple[float, float]:
    """Percentile bootstrap of paired accuracy differences, first minus second."""
    if not first or len(first) != len(second) or replicates < 2:
        raise ValueError("aligned nonempty pairs and at least two replicates required")
    differences = [int(a) - int(b) for a, b in zip(first, second, strict=True)]
    rng = random.Random(seed)
    n = len(differences)
    estimates = sorted(
        sum(differences[rng.randrange(n)] for _ in range(n)) / n
        for _ in range(replicates)
    )
    return estimates[int(0.025 * (replicates - 1))], estimates[
        int(0.975 * (replicates - 1))
    ]


def summarize(
    truth: list[str], outcomes: list[Outcome], labels: tuple[str, ...]
) -> dict:
    """Score all requests, including invalid and failed attempts in denominators."""
    if len(truth) != len(outcomes) or not truth:
        raise ValueError("aligned nonempty outcomes required")
    result = classification_metrics(
        truth, [None if o.failed else o.label for o in outcomes], labels=labels
    )
    costs = sum(o.cloud_cost_usd for o in outcomes)
    correct = result["correct_count"]
    result.update(
        failure_rate=sum(o.failed for o in outcomes) / len(outcomes),
        coverage=sum(o.label in labels and not o.failed for o in outcomes)
        / len(outcomes),
        p95_latency_ms=sorted(o.latency_ms for o in outcomes)[
            ceil(len(outcomes) * 0.95) - 1
        ],
        estimated_cloud_cost_usd=costs,
        estimated_cloud_cost_per_correct_usd=costs / correct if correct else None,
    )
    result["reported_input_tokens"] = sum(o.input_tokens or 0 for o in outcomes)
    result["reported_output_tokens"] = sum(o.output_tokens or 0 for o in outcomes)
    result["token_usage_available_count"] = sum(
        o.input_tokens is not None and o.output_tokens is not None for o in outcomes
    )
    result["ttft_available_count"] = sum(o.ttft_ms is not None for o in outcomes)
    result["mean_ttft_ms"] = (
        sum(o.ttft_ms for o in outcomes if o.ttft_ms is not None)
        / result["ttft_available_count"]
        if result["ttft_available_count"]
        else None
    )
    result["mean_output_tokens_per_second"] = (
        sum(
            o.output_tokens_per_second
            for o in outcomes
            if o.output_tokens_per_second is not None
        )
        / sum(o.output_tokens_per_second is not None for o in outcomes)
        if any(o.output_tokens_per_second is not None for o in outcomes)
        else None
    )
    support = {
        label: sum(row.values()) for label, row in result["confusion_matrix"].items()
    }
    result["per_class_f1"] = {
        label: (
            2
            * result["confusion_matrix"][label][label]
            / (
                support[label]
                + sum(row[label] for row in result["confusion_matrix"].values())
            )
            if support[label]
            + sum(row[label] for row in result["confusion_matrix"].values())
            else 0.0
        )
        for label in labels
    }
    return result


def route(
    examples: list[PairedExample], threshold: float, labels: tuple[str, ...]
) -> tuple[list[Outcome], float]:
    """Use only local confidence and validity to decide whether to call cloud."""
    if not examples or not 0 <= threshold <= 1:
        raise ValueError("nonempty examples and threshold in [0, 1] required")
    if len({e.id for e in examples}) != len(examples):
        raise ValueError("duplicate example IDs")
    outputs, fallback = [], 0
    for e in examples:
        if (
            e.local.cloud_cost_usd < 0
            or e.cloud.cloud_cost_usd < 0
            or min(e.local.latency_ms, e.cloud.latency_ms) < 0
        ):
            raise ValueError("negative cost or latency")
        if not 0 <= e.confidence <= 1:
            raise ValueError("confidence outside [0, 1]")
        if e.local.failed or e.local.label not in labels or e.confidence < threshold:
            fallback += 1
            outputs.append(
                Outcome(
                    e.cloud.label,
                    e.local.latency_ms + e.cloud.latency_ms,
                    e.local.cloud_cost_usd + e.cloud.cloud_cost_usd,
                    e.cloud.failed,
                    (
                        e.local.input_tokens + e.cloud.input_tokens
                        if e.local.input_tokens is not None
                        and e.cloud.input_tokens is not None
                        else None
                    ),
                    (
                        e.local.output_tokens + e.cloud.output_tokens
                        if e.local.output_tokens is not None
                        and e.cloud.output_tokens is not None
                        else None
                    ),
                    e.local.ttft_ms,
                    None,
                )
            )
        else:
            outputs.append(e.local)
    return outputs, fallback / len(examples)


def select_threshold(
    examples: list[PairedExample],
    labels: tuple[str, ...],
    thresholds: list[float],
    *,
    min_accuracy: float,
    max_accuracy_loss: float,
    max_failure_rate: float,
    max_p95_ms: float,
) -> dict:
    """Select on development pairs only. Caller must keep held-out data separate."""
    truth = [e.truth for e in examples]
    baseline = summarize(truth, [e.cloud for e in examples], labels)
    policies = []
    for threshold in thresholds:
        outputs, fallback = route(examples, threshold, labels)
        metrics = summarize(truth, outputs, labels)
        feasible = (
            metrics["accuracy"] >= min_accuracy
            and metrics["accuracy"] >= baseline["accuracy"] - max_accuracy_loss
            and metrics["failure_rate"] <= max_failure_rate
            and metrics["p95_latency_ms"] <= max_p95_ms
        )
        policies.append(
            {
                "threshold": threshold,
                "fallback_rate": fallback,
                "feasible": feasible,
                "metrics": metrics,
            }
        )
    eligible = [p for p in policies if p["feasible"]]
    selected = (
        min(
            eligible,
            key=lambda p: (
                p["metrics"]["estimated_cloud_cost_usd"],
                p["fallback_rate"],
            ),
        )
        if eligible
        else None
    )
    return {
        "cloud_baseline": baseline,
        "policies": policies,
        "selected_threshold": selected["threshold"] if selected else None,
    }


def compare_policies(
    examples: list[PairedExample],
    labels: tuple[str, ...],
    threshold: float,
    *,
    seed: int,
    replicates: int = 2000,
) -> dict:
    """Evaluate a frozen threshold against aligned local and cloud outcomes."""
    routed, fallback = route(examples, threshold, labels)
    truth = [e.truth for e in examples]
    policies = {
        "always_local": [e.local for e in examples],
        "always_cloud": [e.cloud for e in examples],
        "adaptive": routed,
    }
    metrics = {
        name: summarize(truth, outputs, labels) for name, outputs in policies.items()
    }

    def correctness(outputs: list[Outcome]) -> list[bool]:
        return [
            not o.failed and o.label == t for t, o in zip(truth, outputs, strict=True)
        ]

    cloud = correctness(policies["always_cloud"])
    intervals = {
        name: paired_accuracy_interval(
            correctness(outputs), cloud, seed=seed, replicates=replicates
        )
        for name, outputs in policies.items()
        if name != "always_cloud"
    }
    return {
        "policies": metrics,
        "fallback_rate": fallback,
        "accuracy_difference_vs_cloud_95pct": intervals,
        "threshold": threshold,
        "bootstrap_replicates": replicates,
        "local_hardware_energy_cost": "unmeasured",
    }
