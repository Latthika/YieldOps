"""Explicit, deterministic tools used by the five YieldOps agent roles."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from yieldops.common.schemas import InferenceTelemetry, MetricProvenance
from yieldops.workload.profiling import profile_telemetry

from .schemas import (
    CandidateEvidence,
    InfrastructureSignals,
    OptimizationConstraints,
    OptimizationObjective,
)


def profile_workload_tool(records: Iterable[InferenceTelemetry]) -> dict[str, Any]:
    """Build a prompt-free profile from validated request telemetry."""
    profile = profile_telemetry(records)
    return profile.model_dump(mode="json")


def diagnose_infrastructure_tool(
    profile: dict[str, Any], signals: InfrastructureSignals
) -> list[dict[str, Any]]:
    """Report observations and bounded hypotheses; never fill absent sensor data."""
    findings: list[dict[str, Any]] = []
    request_count = int(profile.get("request_count", 0))
    failure_count = int(profile.get("failed_request_count", 0))
    provenance = profile.get("provenance_counts", {})

    if not request_count:
        findings.append(
            {
                "kind": "insufficient_data",
                "evidence": "No request telemetry was supplied.",
                "provenance": "unavailable",
                "confidence": "high",
            }
        )
    else:
        measured = int(provenance.get(MetricProvenance.MEASURED.value, 0))
        simulated = int(provenance.get(MetricProvenance.SIMULATED.value, 0))
        if failure_count:
            findings.append(
                {
                    "kind": "request_failures_observed",
                    "evidence": f"{failure_count} of {request_count} retained requests failed.",
                    "provenance": "mixed"
                    if len(provenance) > 1
                    else next(iter(provenance), "unavailable"),
                    "confidence": "high",
                }
            )
        if simulated:
            findings.append(
                {
                    "kind": "simulated_timing_in_sample",
                    "evidence": f"{simulated} request records contain simulated timings.",
                    "provenance": "simulated",
                    "confidence": "high",
                }
            )
        if measured:
            findings.append(
                {
                    "kind": "measured_timing_in_sample",
                    "evidence": f"{measured} request records contain measured timings.",
                    "provenance": "measured",
                    "confidence": "high",
                }
            )

    signal_fields = {
        "gpu_utilization": signals.gpu_utilization,
        "gpu_memory_used": signals.gpu_memory_used,
        "gpu_memory_total": signals.gpu_memory_total,
        "kv_cache_utilization": signals.kv_cache_utilization,
        "queue_depth": signals.queue_depth,
        "active_requests": signals.active_requests,
    }
    observed = {
        name: observation.model_dump(mode="json")
        for name, observation in signal_fields.items()
        if observation is not None
    }
    missing = [
        name for name, observation in signal_fields.items() if observation is None
    ]
    findings.append(
        {
            "kind": "infrastructure_signal_inventory",
            "observed": observed,
            "unavailable": missing,
            "evidence": (
                "Only caller-supplied observations are listed; unavailable signals are not inferred."
            ),
            "provenance": "measured" if observed else "unavailable",
            "confidence": "high",
        }
    )
    if signals.gpu_utilization is None:
        findings.append(
            {
                "kind": "root_cause_unconfirmed",
                "evidence": "GPU utilization was not supplied, so a GPU bottleneck cannot be established.",
                "provenance": "unavailable",
                "confidence": "high",
            }
        )
    return findings


def evaluate_candidates_tool(
    candidates: Iterable[CandidateEvidence],
    constraints: OptimizationConstraints,
    objective: OptimizationObjective,
) -> dict[str, Any]:
    """Filter by explicit constraints, compute a Pareto set, and select deterministically."""
    items = list(candidates)
    ids = [candidate.candidate_id for candidate in items]
    if len(ids) != len(set(ids)):
        raise ValueError("candidate IDs must be unique")

    evaluated: list[dict[str, Any]] = []
    for candidate in items:
        reasons: list[str] = []
        if candidate.p95_latency_provenance != MetricProvenance.MEASURED:
            reasons.append("P95 latency is not measured")
        if candidate.throughput_provenance != MetricProvenance.MEASURED:
            reasons.append("throughput is not measured")
        if candidate.reliability_provenance != MetricProvenance.MEASURED:
            reasons.append("success rate is not measured")
        if candidate.quality_metric_provenance != MetricProvenance.MEASURED:
            reasons.append("quality metric is not measured")
        if (
            candidate.quality_dataset_provenance.value == "synthetic"
            and not constraints.allow_synthetic_quality_evidence
        ):
            reasons.append(
                "synthetic quality evidence is not allowed by the supplied constraints"
            )
        if candidate.p95_latency_ms > constraints.max_p95_latency_ms:
            reasons.append("P95 latency exceeds the configured limit")
        if candidate.quality_accuracy < constraints.min_quality_accuracy:
            reasons.append("quality accuracy is below the configured minimum")
        if 1 - candidate.success_rate > constraints.max_error_rate:
            reasons.append("error rate exceeds the configured maximum")
        if (
            constraints.min_throughput_requests_per_second is not None
            and candidate.throughput_requests_per_second
            < constraints.min_throughput_requests_per_second
        ):
            reasons.append("throughput is below the configured minimum")
        if constraints.max_cost_per_successful_request_usd is not None:
            if candidate.cost_per_successful_request_usd is None:
                reasons.append(
                    "cost evidence is unavailable but a cost limit was configured"
                )
            elif (
                candidate.cost_per_successful_request_usd
                > constraints.max_cost_per_successful_request_usd
            ):
                reasons.append("cost exceeds the configured limit")
        if objective == OptimizationObjective.MINIMIZE_COST:
            if candidate.cost_per_successful_request_usd is None:
                reasons.append(
                    "cost evidence is unavailable for the selected objective"
                )
        if (
            objective == OptimizationObjective.MINIMIZE_COST
            or constraints.max_cost_per_successful_request_usd is not None
        ) and candidate.cost_provenance not in {
            MetricProvenance.MEASURED,
            MetricProvenance.ESTIMATED,
        }:
            reasons.append("cost evidence must be measured or estimated")
        if (
            constraints.min_gpu_utilization_percent is not None
            or constraints.max_gpu_utilization_percent is not None
        ):
            if candidate.gpu_utilization_provenance != MetricProvenance.MEASURED:
                reasons.append("GPU utilization must have measured provenance")
            elif candidate.gpu_utilization_percent is None:
                reasons.append("GPU utilization is unavailable")
            else:
                if (
                    constraints.min_gpu_utilization_percent is not None
                    and candidate.gpu_utilization_percent
                    < constraints.min_gpu_utilization_percent
                ):
                    reasons.append("GPU utilization is below the configured minimum")
                if (
                    constraints.max_gpu_utilization_percent is not None
                    and candidate.gpu_utilization_percent
                    > constraints.max_gpu_utilization_percent
                ):
                    reasons.append("GPU utilization exceeds the configured maximum")

        evaluated.append(
            {
                "candidate": candidate.model_dump(mode="json"),
                "feasible": not reasons,
                "rejection_reasons": reasons,
            }
        )

    feasible = [item["candidate"] for item in evaluated if item["feasible"]]
    pareto_dimensions = [
        "throughput_requests_per_second",
        "quality_accuracy",
        "p95_latency_ms",
    ]
    if feasible and all(
        item["cost_per_successful_request_usd"] is not None for item in feasible
    ):
        pareto_dimensions.append("cost_per_successful_request_usd")
    pareto = [
        candidate["candidate_id"]
        for candidate in feasible
        if not any(
            other["candidate_id"] != candidate["candidate_id"]
            and _dominates(other, candidate, pareto_dimensions)
            for other in feasible
        )
    ]

    winner = None
    if feasible:
        if objective == OptimizationObjective.MAXIMIZE_THROUGHPUT:
            winner = max(
                feasible,
                key=lambda item: (
                    item["throughput_requests_per_second"],
                    -item["p95_latency_ms"],
                    item["success_rate"],
                ),
            )
        elif objective == OptimizationObjective.MINIMIZE_LATENCY:
            winner = min(
                feasible,
                key=lambda item: (
                    item["p95_latency_ms"],
                    -item["throughput_requests_per_second"],
                    -item["success_rate"],
                ),
            )
        else:
            winner = min(
                feasible,
                key=lambda item: (
                    item["cost_per_successful_request_usd"],
                    item["p95_latency_ms"],
                ),
            )

    return {
        "objective": objective.value,
        "constraints": constraints.model_dump(mode="json"),
        "evaluated_candidate_count": len(evaluated),
        "feasible_candidate_count": len(feasible),
        "candidate_results": evaluated,
        "pareto_front_candidate_ids": pareto,
        "pareto_dimensions": pareto_dimensions,
        "selected_candidate": winner,
        "selection_method": "deterministic lexicographic ranking among candidates passing every explicit constraint",
        "limits": [
            "Only the evidence supplied in this run was evaluated.",
            "Estimated cost is not an invoice or savings measurement.",
            "No infrastructure or model configuration was changed.",
        ],
    }


def verify_benchmark_evidence_tool(
    candidate_evaluation: dict[str, Any],
) -> dict[str, Any]:
    """Independently recheck the optimizer's choice against its recorded constraints."""
    selected = candidate_evaluation.get("selected_candidate")
    if selected is None:
        return {
            "verified": False,
            "candidate_id": None,
            "checks": ["No feasible candidate was selected."],
        }
    constraints = candidate_evaluation["constraints"]
    objective = candidate_evaluation.get("objective")
    checks = [
        selected["p95_latency_provenance"] == MetricProvenance.MEASURED.value,
        selected["throughput_provenance"] == MetricProvenance.MEASURED.value,
        selected["reliability_provenance"] == MetricProvenance.MEASURED.value,
        selected["quality_metric_provenance"] == MetricProvenance.MEASURED.value,
        selected["p95_latency_ms"] <= constraints["max_p95_latency_ms"],
        selected["quality_accuracy"] >= constraints["min_quality_accuracy"],
        1 - selected["success_rate"] <= constraints["max_error_rate"],
        selected["quality_dataset_provenance"] != "synthetic"
        or constraints["allow_synthetic_quality_evidence"],
    ]
    if constraints.get("min_throughput_requests_per_second") is not None:
        checks.append(
            selected["throughput_requests_per_second"]
            >= constraints["min_throughput_requests_per_second"]
        )
    if constraints.get("max_cost_per_successful_request_usd") is not None:
        checks.append(
            selected["cost_per_successful_request_usd"] is not None
            and selected["cost_per_successful_request_usd"]
            <= constraints["max_cost_per_successful_request_usd"]
        )
    if objective == OptimizationObjective.MINIMIZE_COST.value:
        checks.append(selected["cost_per_successful_request_usd"] is not None)
    if (
        objective == OptimizationObjective.MINIMIZE_COST.value
        or constraints.get("max_cost_per_successful_request_usd") is not None
    ):
        checks.append(
            selected.get("cost_provenance")
            in {MetricProvenance.MEASURED.value, MetricProvenance.ESTIMATED.value}
        )
    for key, comparison in (
        ("min_gpu_utilization_percent", lambda value, limit: value >= limit),
        ("max_gpu_utilization_percent", lambda value, limit: value <= limit),
    ):
        if constraints.get(key) is not None:
            value = selected.get("gpu_utilization_percent")
            checks.append(
                value is not None
                and selected.get("gpu_utilization_provenance")
                == MetricProvenance.MEASURED.value
                and comparison(value, constraints[key])
            )
    if objective not in {
        OptimizationObjective.MAXIMIZE_THROUGHPUT.value,
        OptimizationObjective.MINIMIZE_LATENCY.value,
        OptimizationObjective.MINIMIZE_COST.value,
    }:
        checks.append(False)
    return {
        "verified": all(checks),
        "candidate_id": selected["candidate_id"],
        "checks": [
            "all supplied constraints and provenance checks passed"
            if all(checks)
            else "one or more checks failed"
        ],
        "check_count": len(checks),
    }


def _dominates(a: dict[str, Any], b: dict[str, Any], dimensions: list[str]) -> bool:
    """Return whether a is no worse in all dimensions and better in at least one."""
    better_or_equal = True
    strictly_better = False
    for dimension in dimensions:
        a_value = a[dimension]
        b_value = b[dimension]
        if dimension in {"p95_latency_ms", "cost_per_successful_request_usd"}:
            comparison = a_value <= b_value
            strict = a_value < b_value
        else:
            comparison = a_value >= b_value
            strict = a_value > b_value
        better_or_equal &= comparison
        strictly_better |= strict
    return better_or_equal and strictly_better
