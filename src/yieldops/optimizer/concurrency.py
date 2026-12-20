"""Constrained analysis of measured concurrency sweeps and matching quality data."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SweepConstraints(BaseModel):
    """Caller-supplied limits; this module defines no default SLOs."""

    model_config = ConfigDict(extra="forbid")

    max_client_p95_ms: float = Field(gt=0)
    min_quality_accuracy: float = Field(ge=0, le=1)
    max_error_rate: float = Field(ge=0, le=1)
    allow_synthetic_quality: bool = False


def analyze_concurrency_sweep(
    benchmark: dict[str, Any],
    quality: dict[str, Any] | list[dict[str, Any]],
    constraints: SweepConstraints,
) -> dict[str, Any]:
    """Rank measured candidates only when quality evidence matches their config."""
    configuration = benchmark.get("configuration", {})
    summary = benchmark.get("summary", [])
    trials = benchmark.get("trials", [])
    if not configuration or not summary or not trials:
        raise ValueError(
            "benchmark report must include configuration, summary, and trials"
        )

    trials_by_concurrency: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for trial in trials:
        limit = int(trial["concurrency_limit"])
        workload = trial["workload"]
        if workload.get("client_http_latency_ms", {}).get("provenance") != "measured":
            raise ValueError("candidate client latency must have measured provenance")
        if int(workload.get("successful_http_requests", 0)) > int(
            workload.get("requested", 0)
        ):
            raise ValueError("successful request count cannot exceed requested count")
        if int(workload.get("requested", 0)) < 1:
            raise ValueError("each benchmark trial must contain requests")
        trials_by_concurrency[limit].append(workload)

    candidates: list[dict[str, Any]] = []
    for item in summary:
        limit = int(item["concurrency_limit"])
        candidate_trials = trials_by_concurrency.get(limit, [])
        expected_trials = int(item["trial_count"])
        if len(candidate_trials) != expected_trials:
            raise ValueError(
                f"concurrency {limit} trial count does not match its summary"
            )
        requested = sum(int(trial["requested"]) for trial in candidate_trials)
        successful = sum(
            int(trial["successful_http_requests"]) for trial in candidate_trials
        )
        if requested != int(item["requested_requests"]) or successful != int(
            item["successful_requests"]
        ):
            raise ValueError(
                f"concurrency {limit} request totals do not match its summary"
            )

        candidate = {
            "candidate_id": f"concurrency-{limit}",
            "model_name": configuration.get("model_name"),
            "concurrency": limit,
            "trial_count": expected_trials,
            "request_count": requested,
            "success_rate": successful / requested,
            "error_rate": 1 - successful / requested,
            "client_p95_latency_ms": float(item["median_client_p95_ms"]),
            "throughput_requests_per_second": float(item["median_requests_per_second"]),
            "performance_provenance": "measured",
            "quality_evidence": None,
            "quality_config_match": False,
            "feasible": False,
            "rejection_reasons": [],
        }
        reports = quality if isinstance(quality, list) else [quality]
        matches = [
            _match_quality_evidence(configuration, limit, report, constraints)
            for report in reports
        ]
        valid = [match for _, match in matches if match is not None]
        if len(valid) > 1:
            quality_reasons, matched_quality = (
                ["multiple matching quality reports are ambiguous"],
                None,
            )
        elif valid:
            quality_reasons, matched_quality = [], valid[0]
        else:
            quality_reasons = (
                matches[0][0] if matches else ["quality evidence is missing"]
            )
            matched_quality = None
        candidate["quality_evidence"] = matched_quality
        candidate["quality_config_match"] = matched_quality is not None
        rejection_reasons = candidate["rejection_reasons"]
        assert isinstance(rejection_reasons, list)
        rejection_reasons.extend(quality_reasons)
        if candidate["client_p95_latency_ms"] > constraints.max_client_p95_ms:
            rejection_reasons.append("client P95 latency exceeds the supplied limit")
        if candidate["error_rate"] > constraints.max_error_rate:
            rejection_reasons.append("request error rate exceeds the supplied limit")
        if (
            matched_quality is not None
            and matched_quality["accuracy"] < constraints.min_quality_accuracy
        ):
            rejection_reasons.append("quality accuracy is below the supplied minimum")
        candidate["feasible"] = not rejection_reasons
        candidates.append(candidate)

    feasible = [candidate for candidate in candidates if candidate["feasible"]]
    frontier = [
        item["candidate_id"]
        for item in candidates
        if not any(
            other["candidate_id"] != item["candidate_id"]
            and other["throughput_requests_per_second"]
            >= item["throughput_requests_per_second"]
            and other["client_p95_latency_ms"] <= item["client_p95_latency_ms"]
            and (
                other["throughput_requests_per_second"]
                > item["throughput_requests_per_second"]
                or other["client_p95_latency_ms"] < item["client_p95_latency_ms"]
            )
            for other in candidates
        )
    ]
    selected = (
        max(
            feasible,
            key=lambda candidate: (
                candidate["throughput_requests_per_second"],
                -candidate["client_p95_latency_ms"],
            ),
        )
        if feasible
        else None
    )
    return {
        "experiment": benchmark.get("experiment"),
        "decision_scope": "exploratory local benchmark analysis only; supplied thresholds are not production SLOs",
        "objective": "maximize_throughput subject to supplied quality, P95, and error constraints",
        "constraints": constraints.model_dump(mode="json"),
        "candidate_count": len(candidates),
        "feasible_candidate_count": len(feasible),
        "candidates": candidates,
        "measured_performance_pareto_front": frontier,
        "selected_candidate": selected,
        "recommendation_status": "candidate_selected"
        if selected
        else "withheld_no_feasible_candidate",
        "limits": [
            "A recommendation applies only to the measured model, hardware, workload, and benchmark settings.",
            "Quality evidence is used only when model and generation parameters match the candidate configuration.",
            "Synthetic quality evidence is diagnostic and requires explicit opt-in.",
            "No system configuration or infrastructure was changed.",
        ],
    }


def _match_quality_evidence(
    benchmark_configuration: dict[str, Any],
    concurrency: int,
    quality: dict[str, Any],
    constraints: SweepConstraints,
) -> tuple[list[str], dict[str, Any] | None]:
    reasons: list[str] = []
    quality_parameters = quality.get("request_parameters", {})
    compare_fields = {
        "model_name": (
            quality.get("model_name"),
            benchmark_configuration.get("model_name"),
        ),
        "max_output_tokens": (
            quality_parameters.get("max_output_tokens"),
            benchmark_configuration.get("max_output_tokens"),
        ),
        "temperature": (
            quality_parameters.get("temperature"),
            benchmark_configuration.get("temperature"),
        ),
        "top_p": (
            quality_parameters.get("top_p"),
            benchmark_configuration.get("top_p"),
        ),
        "concurrency": (quality_parameters.get("concurrency"), concurrency),
    }
    mismatched = [
        field
        for field, (quality_value, benchmark_value) in compare_fields.items()
        if quality_value != benchmark_value
    ]
    if mismatched:
        reasons.append(
            "quality evidence does not match candidate settings: "
            + ", ".join(mismatched)
        )
    if quality.get("quality_metric_provenance") != "measured":
        reasons.append("quality metric provenance is missing or not measured")
    if (
        benchmark_configuration.get("model_revision")
        and quality.get("model_revision") != benchmark_configuration["model_revision"]
    ):
        reasons.append("model revision does not match the benchmark")
    if "served_models" in quality and quality["served_models"] != [
        benchmark_configuration.get("model_name")
    ]:
        reasons.append("served model does not match the benchmark model")
    provenance = quality.get("quality_dataset_provenance")
    if provenance not in {"synthetic", "representative"}:
        reasons.append("quality dataset provenance is missing or unknown")
    if provenance == "synthetic" and not constraints.allow_synthetic_quality:
        reasons.append(
            "synthetic quality evidence is not allowed by the supplied constraints"
        )
    if int(quality.get("request_failure_count", 1)) != 0:
        reasons.append("quality evaluation contains request failures")
    metrics = quality.get("metrics", {})
    if not metrics or int(metrics.get("sample_count", 0)) < 1:
        reasons.append("quality metrics or sample count are missing")
    if reasons:
        return reasons, None
    return [], {
        "accuracy": float(metrics["accuracy"]),
        "macro_f1": float(metrics["macro_f1"]),
        "sample_count": int(metrics["sample_count"]),
        "dataset": quality.get("dataset"),
        "dataset_provenance": provenance,
        "metric_provenance": quality["quality_metric_provenance"],
    }
