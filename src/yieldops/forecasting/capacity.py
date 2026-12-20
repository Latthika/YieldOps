"""Translate demand forecasts into explicit fluid-model capacity scenarios."""

from __future__ import annotations

from math import ceil

from pydantic import BaseModel, ConfigDict, Field


class CapacityScenario(BaseModel):
    """Inputs for a single homogeneous GPU pool with a constant service rate."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    demand_requests_per_second: list[float] = Field(min_length=1, max_length=10000)
    interval_seconds: float = Field(gt=0)
    requests_per_second_per_gpu: float = Field(gt=0)
    target_utilization: float = Field(gt=0, le=1)
    available_gpus: int = Field(ge=0)
    initial_backlog_requests: float = Field(default=0, ge=0)
    queue_delay_budget_seconds: float | None = Field(default=None, gt=0)
    demand_source: str = Field(min_length=1, max_length=256)
    service_rate_source: str = Field(min_length=1, max_length=256)

    def model_post_init(self, context) -> None:
        if any(rate < 0 for rate in self.demand_requests_per_second):
            raise ValueError("demand rates cannot be negative")


def estimate_capacity(scenario: CapacityScenario) -> dict[str, object]:
    """Estimate fluid backlog and GPU counts using supplied rates."""
    backlog = scenario.initial_backlog_requests
    capacity = scenario.available_gpus * scenario.requests_per_second_per_gpu
    intervals = []
    for index, demand in enumerate(scenario.demand_requests_per_second):
        start_backlog = backlog
        backlog = max(0, backlog + (demand - capacity) * scenario.interval_seconds)
        # Fluid virtual wait assumes FIFO service at the fixed available rate.
        # With zero service, positive backlog has no finite estimated wait.
        wait = backlog / capacity if capacity > 0 else (0.0 if backlog == 0 else None)
        congested = (
            None
            if scenario.queue_delay_budget_seconds is None
            else wait is None or wait > scenario.queue_delay_budget_seconds
        )
        required = ceil(
            demand
            / (scenario.requests_per_second_per_gpu * scenario.target_utilization)
        )
        intervals.append(
            {
                "interval": index,
                "demand_requests_per_second": demand,
                "required_gpus_at_target": required,
                "estimated_start_backlog_requests": round(start_backlog, 6),
                "estimated_end_backlog_requests": round(backlog, 6),
                "estimated_end_queue_delay_seconds": round(wait, 6)
                if wait is not None
                else None,
                "queue_delay_unbounded": wait is None,
                "queue_delay_budget_exceeded": congested,
            }
        )
    return {
        "provenance": "estimated",
        "method": "constant-rate fluid queue",
        "demand_source": scenario.demand_source,
        "service_rate_source": scenario.service_rate_source,
        "available_gpus": scenario.available_gpus,
        "target_utilization": scenario.target_utilization,
        "queue_delay_budget_seconds": scenario.queue_delay_budget_seconds,
        "queue_delay_method": "end backlog / available service rate; FIFO fluid approximation",
        "congested_interval_count": sum(
            item["queue_delay_budget_exceeded"] is True for item in intervals
        )
        if scenario.queue_delay_budget_seconds is not None
        else None,
        "peak_required_gpus": max(
            item["required_gpus_at_target"] for item in intervals
        ),
        "peak_end_backlog_requests": max(
            item["estimated_end_backlog_requests"] for item in intervals
        ),
        "intervals": intervals,
        "execution_performed": False,
        "limits": "Assumes linear GPU scaling and constant service rate; excludes batching, startup and tail latency.",
    }
