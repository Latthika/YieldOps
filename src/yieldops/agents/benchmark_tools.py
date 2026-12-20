"""Bounded benchmark tools for agent evaluation without shell access."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from yieldops.optimizer.routing import RoutingStudy, evaluate_routing
from yieldops.optimizer.task_comparison import (
    TaskLimits,
    TaskReport,
    compare_task_reports,
)


class BenchmarkToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: Literal["routing_policy_evaluation"]
    study: RoutingStudy
    allow_synthetic: bool = False
    candidate_id_by_policy: dict[
        Literal["always_cheap", "always_strong", "threshold"], str
    ]


class BenchmarkToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str
    status: Literal["completed", "rejected"]
    reason: str | None = None
    report: dict[str, object] = Field(default_factory=dict)
    infrastructure_changed: bool = False


class TaskComparisonToolRequest(BaseModel):
    """Review supplied matched reports without launching a benchmark."""

    model_config = ConfigDict(extra="forbid")
    baseline: TaskReport
    candidate: TaskReport
    limits: TaskLimits
    candidate_id: str = Field(min_length=1, max_length=100)
    compare_models: bool = False


def run_task_comparison_tool(request: TaskComparisonToolRequest) -> dict:
    return compare_task_reports(
        request.baseline,
        request.candidate,
        request.limits,
        compare_models=request.compare_models,
    )


def run_benchmark_tool(request: BenchmarkToolRequest) -> BenchmarkToolResult:
    """Evaluate supplied paired outcomes using a fixed allowlisted tool."""
    if request.study.provenance == "synthetic" and not request.allow_synthetic:
        return BenchmarkToolResult(
            tool=request.tool,
            status="rejected",
            reason="synthetic evidence requires explicit opt-in",
        )
    return BenchmarkToolResult(
        tool=request.tool, status="completed", report=evaluate_routing(request.study)
    )
