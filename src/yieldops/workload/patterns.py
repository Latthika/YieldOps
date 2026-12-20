"""Explainable workload-pattern classification from time-bucket counts."""

from __future__ import annotations

from datetime import datetime, timedelta
from statistics import mean, pstdev

from pydantic import BaseModel, ConfigDict, Field


class PatternThresholds(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    minimum_buckets: int = Field(default=5, ge=3)
    burst_peak_to_mean: float = Field(default=2, gt=1)
    variable_cv: float = Field(default=0.5, gt=0)


def classify_pattern(
    counts: list[int], thresholds: PatternThresholds | None = None
) -> dict[str, object]:
    """Classify equally spaced counts using explicit, configurable thresholds."""
    thresholds = thresholds or PatternThresholds()
    if any(count < 0 for count in counts):
        raise ValueError("bucket counts cannot be negative")
    if len(counts) < thresholds.minimum_buckets or not any(counts):
        return {
            "pattern": "insufficient_data",
            "bucket_count": len(counts),
            "provenance": "estimated",
        }
    average = mean(counts)
    peak_ratio = max(counts) / average
    cv = pstdev(counts) / average
    pattern = (
        "bursty"
        if peak_ratio >= thresholds.burst_peak_to_mean
        else "variable"
        if cv >= thresholds.variable_cv
        else "steady"
    )
    return {
        "pattern": pattern,
        "bucket_count": len(counts),
        "mean_requests": average,
        "peak_to_mean": peak_ratio,
        "coefficient_of_variation": cv,
        "thresholds": thresholds.model_dump(),
        "provenance": "estimated",
    }


def classify_minute_counts(counts: dict[str, int]) -> dict[str, object]:
    """Fill gaps in the latest 24 hours of retained minute buckets."""
    if not counts:
        return classify_pattern([])
    parsed = {datetime.fromisoformat(key): value for key, value in counts.items()}
    end = max(parsed)
    start = max(min(parsed), end - timedelta(minutes=1439))
    minutes = int((end - start).total_seconds() // 60) + 1
    result = classify_pattern(
        [parsed.get(start + timedelta(minutes=index), 0) for index in range(minutes)]
    )
    return result | {"window_start": start.isoformat(), "window_end": end.isoformat()}
