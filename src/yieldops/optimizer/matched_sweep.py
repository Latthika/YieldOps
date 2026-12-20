"""Evaluate matched quality and performance trials under explicit constraints."""

from statistics import median
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MatchedConstraints(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    min_accuracy: float = Field(ge=0, le=1)
    max_client_p95_ms: float = Field(gt=0)
    max_error_rate: float = Field(ge=0, le=1)
    allow_synthetic: bool = False


class MatchedQuality(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    sample_count: int = Field(ge=1)
    correct_count: int = Field(ge=0)


class MatchedTrial(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    requests: int = Field(ge=1)
    successful: int = Field(ge=0)
    requests_per_second: float = Field(ge=0)
    client_p95_ms: float = Field(ge=0)
    quality: MatchedQuality


class MatchedReport(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    model: str = Field(min_length=1)
    model_revision: str | None = None
    dataset: str = Field(min_length=1)
    dataset_provenance: Literal["synthetic", "representative", "unknown"]
    configuration: dict[str, int | float]
    trials: list[MatchedTrial] = Field(min_length=1, max_length=100)


def evaluate_matched_sweep(
    reports: list[MatchedReport], constraints: MatchedConstraints
) -> dict:
    """Compare matched reports, withholding selection when evidence fails gates."""
    if not reports:
        raise ValueError("at least one report is required")
    first = reports[0]
    common = {
        k: v
        for k, v in first.configuration.items()
        if k not in {"concurrency", "repetitions"}
    }
    candidates = []
    seen = set()
    for report in reports:
        settings = {
            k: v
            for k, v in report.configuration.items()
            if k not in {"concurrency", "repetitions"}
        }
        if (
            report.model != first.model
            or report.model_revision != first.model_revision
            or report.dataset != first.dataset
            or report.dataset_provenance != first.dataset_provenance
            or settings != common
        ):
            raise ValueError(
                "reports must match model, revision, dataset and generation settings"
            )
        concurrency = report.configuration.get("concurrency")
        if (
            concurrency is None
            or concurrency < 1
            or int(concurrency) != concurrency
            or concurrency in seen
        ):
            raise ValueError("concurrency must be positive and unique")
        seen.add(concurrency)
        declared_repetitions = report.configuration.get("repetitions")
        if declared_repetitions is not None and declared_repetitions != len(
            report.trials
        ):
            raise ValueError("declared repetitions do not match trial count")
        total = sum(t.requests for t in report.trials)
        successes = sum(t.successful for t in report.trials)
        if any(
            t.successful > t.requests
            or t.quality.sample_count != t.requests
            or not 0 <= t.quality.correct_count <= t.successful
            for t in report.trials
        ):
            raise ValueError("inconsistent trial counts")
        accuracy = sum(t.quality.correct_count for t in report.trials) / total
        error = 1 - successes / total
        p95 = median(t.client_p95_ms for t in report.trials)
        throughput = median(t.requests_per_second for t in report.trials)
        reasons = []
        if not report.model_revision:
            reasons.append("verified model revision is missing")
        if report.dataset_provenance == "unknown" or (
            report.dataset_provenance == "synthetic" and not constraints.allow_synthetic
        ):
            reasons.append("dataset provenance does not meet the supplied policy")
        if accuracy < constraints.min_accuracy:
            reasons.append("accuracy below minimum")
        if p95 > constraints.max_client_p95_ms:
            reasons.append("client P95 above maximum")
        if error > constraints.max_error_rate:
            reasons.append("error rate above maximum")
        candidates.append(
            {
                "concurrency": int(concurrency),
                "accuracy": accuracy,
                "error_rate": error,
                "median_client_p95_ms": p95,
                "median_requests_per_second": throughput,
                "rejection_reasons": reasons,
            }
        )
    feasible = [c for c in candidates if not c["rejection_reasons"]]
    selected = (
        max(
            feasible,
            key=lambda c: (c["median_requests_per_second"], -c["median_client_p95_ms"]),
        )
        if feasible
        else None
    )
    return {
        "model": first.model,
        "model_revision": first.model_revision,
        "dataset_provenance": first.dataset_provenance,
        "constraints": constraints.model_dump(),
        "candidates": candidates,
        "selected_candidate": selected,
        "execution_performed": False,
        "limits": "Report provenance and representativeness are operator declarations. No cost or GPU evidence is inferred.",
    }
