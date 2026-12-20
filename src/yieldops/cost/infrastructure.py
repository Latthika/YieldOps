"""Estimate infrastructure allocation from explicit GPU billing intervals."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AllocationInterval(BaseModel):
    """One billed GPU interval with explicitly assigned fractions."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    gpu_id: str = Field(min_length=1, max_length=128)
    start: datetime
    end: datetime
    usd_per_gpu_hour: float = Field(ge=0)
    workload_shares: dict[str, float]
    rate_source: str = Field(min_length=1, max_length=256)
    allocation_source: str = Field(min_length=1, max_length=256)
    idle_fraction: float | None = Field(default=None, ge=0, le=1)
    idle_source: str | None = Field(default=None, min_length=1, max_length=256)
    utilization_percent: float | None = Field(default=None, ge=0, le=100)
    utilization_source: str | None = Field(default=None, min_length=1, max_length=256)

    @model_validator(mode="after")
    def validate_interval(self) -> AllocationInterval:
        if self.start.utcoffset() is None or self.end.utcoffset() is None:
            raise ValueError("interval timestamps must include time zones")
        if self.end <= self.start:
            raise ValueError("interval end must follow start")
        if any(
            not name or not 0 <= share <= 1
            for name, share in self.workload_shares.items()
        ):
            raise ValueError(
                "workload shares must have names and be between zero and one"
            )
        if sum(self.workload_shares.values()) > 1 + 1e-9:
            raise ValueError("workload shares cannot exceed one GPU")
        if (self.idle_fraction is None) != (self.idle_source is None):
            raise ValueError("idle fraction and source must be supplied together")
        if (self.utilization_percent is None) != (self.utilization_source is None):
            raise ValueError("utilization and source must be supplied together")
        if self.idle_fraction is not None and (
            sum(self.workload_shares.values()) + self.idle_fraction > 1 + 1e-9
        ):
            raise ValueError("idle and workload shares cannot exceed one GPU")
        if any(
            source is not None and not source.strip()
            for source in (self.idle_source, self.utilization_source)
        ):
            raise ValueError("measurement sources cannot be blank")
        return self


class InfrastructureCostStudy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intervals: list[AllocationInterval] = Field(min_length=1, max_length=10000)

    @model_validator(mode="after")
    def validate_no_double_billing(self) -> InfrastructureCostStudy:
        by_gpu: dict[str, list[AllocationInterval]] = defaultdict(list)
        for interval in self.intervals:
            by_gpu[interval.gpu_id].append(interval)
        for intervals in by_gpu.values():
            ordered = sorted(intervals, key=lambda item: item.start)
            if any(left.end > right.start for left, right in zip(ordered, ordered[1:])):
                raise ValueError("billed intervals for the same GPU cannot overlap")
        return self


def estimate_infrastructure_cost(study: InfrastructureCostStudy) -> dict[str, object]:
    """Allocate billed GPU time by supplied shares and retain the unassigned cost."""
    by_workload: dict[str, float] = defaultdict(float)
    billed = unassigned = gpu_hours = 0.0
    idle_cost = idle_hours = idle_covered_hours = 0.0
    utilization_weighted = utilization_hours = 0.0
    for interval in study.intervals:
        hours = (interval.end - interval.start).total_seconds() / 3600
        cost = hours * interval.usd_per_gpu_hour
        gpu_hours += hours
        billed += cost
        for workload, share in interval.workload_shares.items():
            by_workload[workload] += cost * share
        idle_fraction = interval.idle_fraction or 0
        if interval.idle_fraction is not None:
            idle_covered_hours += hours
            idle_hours += hours * idle_fraction
            idle_cost += cost * idle_fraction
        if interval.utilization_percent is not None:
            utilization_hours += hours
            utilization_weighted += hours * interval.utilization_percent
        unassigned += cost * max(
            0, 1 - sum(interval.workload_shares.values()) - idle_fraction
        )
    return {
        "provenance": "estimated",
        "currency": "USD",
        "formula": "GPU hours × supplied USD/GPU-hour × workload share",
        "measurement_start_utc": min(i.start for i in study.intervals)
        .astimezone(timezone.utc)
        .isoformat(),
        "measurement_end_utc": max(i.end for i in study.intervals)
        .astimezone(timezone.utc)
        .isoformat(),
        "billed_gpu_hours": round(gpu_hours, 9),
        "estimated_total_usd": round(billed, 12),
        "estimated_by_workload_usd": {
            name: round(cost, 12) for name, cost in sorted(by_workload.items())
        },
        "estimated_unassigned_usd": round(unassigned, 12),
        "estimated_evidenced_idle_usd": round(idle_cost, 12)
        if idle_covered_hours
        else None,
        "evidenced_idle_gpu_hours": round(idle_hours, 9)
        if idle_covered_hours
        else None,
        "idle_evidence_gpu_hours": round(idle_covered_hours, 9),
        "time_weighted_utilization_percent": round(
            utilization_weighted / utilization_hours, 6
        )
        if utilization_hours
        else None,
        "utilization_evidence_gpu_hours": round(utilization_hours, 9),
        "idle_sources": sorted(
            {item.idle_source for item in study.intervals if item.idle_source}
        ),
        "utilization_sources": sorted(
            {
                item.utilization_source
                for item in study.intervals
                if item.utilization_source
            }
        ),
        "rate_sources": sorted({item.rate_source for item in study.intervals}),
        "allocation_sources": sorted(
            {item.allocation_source for item in study.intervals}
        ),
        "unassigned_interpretation": "Unassigned time excludes supplied idle fractions and may include missing attribution.",
        "utilization_method": "GPU-hour weighted supplied utilization over covered intervals only.",
        "billing_verified": False,
    }
