"""Typed requests and evidence contracts for the YieldOps agent workflow."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from yieldops.agents.benchmark_probe import SimulatedComparison, SimulatorBenchmark
from yieldops.agents.benchmark_tools import (
    BenchmarkToolRequest,
    TaskComparisonToolRequest,
)
from yieldops.agents.diagnostics import DiagnosticSeries
from yieldops.agents.local_benchmark import LocalBenchmarkRequest
from yieldops.common.schemas import MetricProvenance


class OptimizationObjective(StrEnum):
    MAXIMIZE_THROUGHPUT = "maximize_throughput"
    MINIMIZE_LATENCY = "minimize_latency"
    MINIMIZE_COST = "minimize_cost"


class QualityDatasetProvenance(StrEnum):
    SYNTHETIC = "synthetic"
    REPRESENTATIVE = "representative"


class InfrastructureObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: float = Field(ge=0)
    unit: Literal["percent", "MiB", "requests"]
    provenance: MetricProvenance
    source: str = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def validate_percentage(self) -> "InfrastructureObservation":
        if self.unit == "percent" and self.value > 100:
            raise ValueError("percentage observations must be between 0 and 100")
        return self


class InfrastructureSignals(BaseModel):
    model_config = ConfigDict(extra="forbid")

    gpu_utilization: InfrastructureObservation | None = None
    gpu_memory_used: InfrastructureObservation | None = None
    gpu_memory_total: InfrastructureObservation | None = None
    queue_depth: InfrastructureObservation | None = None
    active_requests: InfrastructureObservation | None = None
    kv_cache_utilization: InfrastructureObservation | None = None

    @model_validator(mode="after")
    def validate_related_metrics(self) -> "InfrastructureSignals":
        if self.gpu_utilization and self.gpu_utilization.unit != "percent":
            raise ValueError("gpu_utilization must use percent")
        if self.kv_cache_utilization and self.kv_cache_utilization.unit != "percent":
            raise ValueError("kv_cache_utilization must use percent")
        if self.queue_depth and self.queue_depth.unit != "requests":
            raise ValueError("queue_depth must use requests")
        if self.active_requests and self.active_requests.unit != "requests":
            raise ValueError("active_requests must use requests")
        if self.gpu_memory_used and self.gpu_memory_used.unit != "MiB":
            raise ValueError("gpu_memory_used must use MiB")
        if self.gpu_memory_total and self.gpu_memory_total.unit != "MiB":
            raise ValueError("gpu_memory_total must use MiB")
        if (
            self.gpu_memory_used
            and self.gpu_memory_total
            and self.gpu_memory_used.value > self.gpu_memory_total.value
        ):
            raise ValueError("used GPU memory cannot exceed total GPU memory")
        return self


class CandidateEvidence(BaseModel):
    """One configuration's measured benchmark and labeled quality evidence."""

    model_config = ConfigDict(extra="forbid")

    candidate_id: str = Field(min_length=1, max_length=100)
    model_name: str = Field(min_length=1, max_length=128)
    model_revision: str | None = Field(default=None, min_length=1, max_length=256)
    concurrency: int = Field(ge=1)
    p95_latency_ms: float = Field(gt=0)
    p95_latency_provenance: MetricProvenance
    throughput_requests_per_second: float = Field(gt=0)
    throughput_provenance: MetricProvenance
    success_rate: float = Field(ge=0, le=1)
    reliability_provenance: MetricProvenance
    quality_accuracy: float = Field(ge=0, le=1)
    quality_macro_f1: float = Field(ge=0, le=1)
    quality_sample_count: int = Field(ge=1)
    quality_dataset_id: str = Field(min_length=1, max_length=128)
    quality_dataset_provenance: QualityDatasetProvenance
    quality_metric_provenance: MetricProvenance
    cost_per_successful_request_usd: float | None = Field(default=None, ge=0)
    cost_provenance: MetricProvenance | None = None
    gpu_utilization_percent: float | None = Field(default=None, ge=0, le=100)
    gpu_utilization_provenance: MetricProvenance | None = None

    @model_validator(mode="after")
    def validate_optional_provenance(self) -> "CandidateEvidence":
        if (self.cost_per_successful_request_usd is None) != (
            self.cost_provenance is None
        ):
            raise ValueError("cost value and provenance must be supplied together")
        if (self.gpu_utilization_percent is None) != (
            self.gpu_utilization_provenance is None
        ):
            raise ValueError("GPU utilization and provenance must be supplied together")
        return self


class OptimizationConstraints(BaseModel):
    """Explicit user constraints. There are no implicit SLO or quality defaults."""

    model_config = ConfigDict(extra="forbid")

    max_p95_latency_ms: float = Field(gt=0)
    min_quality_accuracy: float = Field(ge=0, le=1)
    max_error_rate: float = Field(ge=0, le=1)
    min_throughput_requests_per_second: float | None = Field(default=None, gt=0)
    max_cost_per_successful_request_usd: float | None = Field(default=None, ge=0)
    min_gpu_utilization_percent: float | None = Field(default=None, ge=0, le=100)
    max_gpu_utilization_percent: float | None = Field(default=None, ge=0, le=100)
    allow_synthetic_quality_evidence: bool = False

    @model_validator(mode="after")
    def validate_gpu_range(self) -> "OptimizationConstraints":
        if (
            self.min_gpu_utilization_percent is not None
            and self.max_gpu_utilization_percent is not None
            and self.min_gpu_utilization_percent > self.max_gpu_utilization_percent
        ):
            raise ValueError("minimum GPU utilization cannot exceed maximum")
        return self


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
    reviewer: str = Field(min_length=1, max_length=128)
    note: str | None = Field(default=None, max_length=1000)


class OptimizationAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    constraints: OptimizationConstraints
    objective: OptimizationObjective
    candidates: list[CandidateEvidence] = Field(max_length=50)
    infrastructure: InfrastructureSignals = Field(default_factory=InfrastructureSignals)
    benchmark_tool: BenchmarkToolRequest | None = None
    task_comparison: TaskComparisonToolRequest | None = None
    diagnostic_series: DiagnosticSeries | None = None
    simulator_benchmark: SimulatorBenchmark | None = None
    simulated_comparison: SimulatedComparison | None = None
    local_benchmark: LocalBenchmarkRequest | None = None


class OptimizationAssessmentResponse(BaseModel):
    thread_id: str
    status: Literal["awaiting_approval", "complete"]
    workload_profile: dict[str, object]
    workload_interpretation: str
    infrastructure_findings: list[dict[str, object]]
    infrastructure_interpretation: str
    candidate_evaluation: dict[str, object]
    benchmark_review: dict[str, object]
    policy_status: str
    recommendation: dict[str, object] | None
    approval_token: str | None = None
    execution_performed: bool = False


class OptimizationApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_token: str = Field(min_length=32, max_length=256)
    decision: ApprovalDecision


class OptimizationApprovalResponse(BaseModel):
    thread_id: str
    status: Literal["complete"]
    policy_status: str
    approval_decision: dict[str, object] | None
    recommendation: dict[str, object] | None
    execution_performed: bool = False
