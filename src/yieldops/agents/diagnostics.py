"""Rank explainable diagnostic hypotheses from supplied time-aligned signals."""

from __future__ import annotations

from math import sqrt
from statistics import mean

from pydantic import BaseModel, ConfigDict, Field


class DiagnosticWindow(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    latency_ms: float = Field(gt=0)
    queue_depth: float | None = Field(default=None, ge=0)
    gpu_utilization_percent: float | None = Field(default=None, ge=0, le=100)
    gpu_memory_percent: float | None = Field(default=None, ge=0, le=100)
    kv_cache_utilization_percent: float | None = Field(default=None, ge=0, le=100)


class DiagnosticSeries(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1, max_length=128)
    provenance: str = Field(pattern="^(measured|simulated)$")
    windows: list[DiagnosticWindow] = Field(min_length=3, max_length=1000)


def _correlation(x: list[float], y: list[float]) -> float | None:
    mx, my = mean(x), mean(y)
    numerator = sum((a - mx) * (b - my) for a, b in zip(x, y))
    denominator = sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
    return numerator / denominator if denominator else None


def rank_hypotheses(series: DiagnosticSeries) -> list[dict[str, object]]:
    """Rank associations with latency; correlation cannot establish root cause."""
    findings = []
    for field, hypothesis in (
        ("queue_depth", "queue_congestion"),
        ("gpu_utilization_percent", "gpu_compute_pressure"),
        ("gpu_memory_percent", "gpu_memory_pressure"),
        ("kv_cache_utilization_percent", "kv_cache_pressure"),
    ):
        pairs = [
            (w.latency_ms, getattr(w, field))
            for w in series.windows
            if getattr(w, field) is not None
        ]
        if len(pairs) < 3:
            continue
        correlation = _correlation([a for a, _ in pairs], [b for _, b in pairs])
        if correlation is None or correlation <= 0:
            continue
        findings.append(
            {
                "hypothesis": hypothesis,
                "signal": field,
                "pearson_correlation": round(correlation, 6),
                "sample_count": len(pairs),
                "provenance": series.provenance,
                "source": series.source,
                "root_cause_confirmed": False,
            }
        )
    return sorted(
        findings, key=lambda item: (-item["pearson_correlation"], item["signal"])
    )
