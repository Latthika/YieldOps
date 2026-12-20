"""Compare matched multi-task reports under explicit acceptance limits."""

from statistics import median
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TaskLimits(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    min_task_accuracy: float = Field(gt=0, le=1)
    max_p95_ms: float = Field(gt=0)
    max_error_rate: float = Field(ge=0, le=1)
    min_cost_reduction: float = Field(ge=0, lt=1)
    allow_synthetic: bool = False


class TaskGroup(BaseModel):
    model_config = ConfigDict(extra="ignore")
    count: int = Field(ge=1)
    correct: int = Field(ge=0)
    failed: int = Field(ge=0)


class TaskTrial(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    requests: int = Field(ge=1)
    successful_requests: int = Field(ge=0)
    correct_tasks: int = Field(ge=0)
    elapsed_seconds: float = Field(gt=0)
    client_p95_ms: float = Field(ge=0)
    requests_per_second: float = Field(gt=0)
    tasks: dict[str, TaskGroup]


class TaskReport(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    model: str = Field(min_length=1)
    model_revision: str = Field(min_length=1)
    warmup_requests: int = Field(default=0, ge=0, le=10)
    trial_order: Literal["sequential", "interleaved", "unknown"] = "unknown"
    order_seed: int | None = None
    performance_provenance: Literal["measured", "simulated", "unknown"]
    quality_metric_provenance: Literal["measured", "simulated", "unknown"]
    dataset_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    dataset_provenance: Literal["synthetic", "representative", "unknown"]
    dataset_source: str | None = None
    generation_settings: dict[str, int | float]
    correctness_rules: dict
    prompt_format: Literal["direct", "task_instructions"]
    cost_assumptions: dict
    environment: dict[str, str] = Field(default_factory=dict)
    results: list[dict] = Field(min_length=1)


def compare_task_reports(
    baseline: TaskReport,
    candidate: TaskReport,
    limits: TaskLimits,
    *,
    compare_models: bool = False,
) -> dict:
    """Require matched evidence and a supplied rate before selecting a candidate."""
    if any(
        r.performance_provenance != "measured"
        or r.quality_metric_provenance != "measured"
        for r in (baseline, candidate)
    ):
        raise ValueError("measured performance and quality provenance are required")
    if compare_models:
        if baseline.model == candidate.model:
            raise ValueError("model comparison requires distinct models")
        for key in ("hardware", "serving_engine", "allocation"):
            if not baseline.environment.get(key) or (
                baseline.environment.get(key) != candidate.environment.get(key)
            ):
                raise ValueError(
                    f"model comparison requires matching environment {key}"
                )
        for report in (baseline, candidate):
            if not report.model_revision.strip():
                raise ValueError("model comparison requires model revisions")
    for key in (
        *(("model", "model_revision") if not compare_models else ()),
        "dataset_sha256",
        "dataset_provenance",
        "dataset_source",
        "generation_settings",
        "correctness_rules",
        "prompt_format",
        "warmup_requests",
        "trial_order",
        "order_seed",
    ):
        if getattr(baseline, key) != getattr(candidate, key):
            raise ValueError(f"reports differ in {key}")
    rates = [r.cost_assumptions.get("hourly_usd") for r in (baseline, candidate)]
    if rates[0] != rates[1]:
        raise ValueError("reports must use the same hourly allocation rate")
    if compare_models and rates[0] is not None:
        sources = [r.cost_assumptions.get("rate_source") for r in (baseline, candidate)]
        if (
            not isinstance(sources[0], str)
            or not sources[0].strip()
            or sources[0] != sources[1]
        ):
            raise ValueError("model comparison requires matching rate sources")
    if rates[0] is not None and (
        isinstance(rates[0], bool)
        or not isinstance(rates[0], (int, float))
        or not 0 < rates[0] < float("inf")
    ):
        raise ValueError("hourly allocation rate must be finite and positive")
    task_counts = None

    def summarize(report: TaskReport) -> dict:
        nonlocal task_counts
        if len(report.results) != 1:
            raise ValueError("provide one concurrency level per report")
        level = report.results[0]
        concurrency = level.get("concurrency")
        if type(concurrency) is not int or concurrency < 1:
            raise ValueError("invalid concurrency")
        trials = [TaskTrial.model_validate(t) for t in level.get("trials", [])]
        if not trials:
            raise ValueError("missing trials")
        for trial in trials:
            counts = {k: v.count for k, v in trial.tasks.items()}
            if set(counts) != {
                "structured_extraction",
                "summarization",
                "question_answering",
            }:
                raise ValueError("all task categories are required")
            if task_counts is None:
                task_counts = counts
            if counts != task_counts:
                raise ValueError("task counts differ across trials")
            if (
                sum(counts.values()) != trial.requests
                or sum(t.correct for t in trial.tasks.values()) != trial.correct_tasks
                or sum(t.failed for t in trial.tasks.values())
                != trial.requests - trial.successful_requests
                or any(t.correct + t.failed > t.count for t in trial.tasks.values())
            ):
                raise ValueError("inconsistent task counts")
        total = sum(t.requests for t in trials)
        correct = sum(t.correct_tasks for t in trials)
        seconds = sum(t.elapsed_seconds for t in trials)
        cost = seconds * rates[0] / 3600 if rates[0] is not None else None
        return {
            "concurrency": concurrency,
            "trial_count": len(trials),
            "accuracy": correct / total,
            "median_requests_per_second": median(t.requests_per_second for t in trials),
            "task_accuracy": {
                k: sum(t.tasks[k].correct for t in trials)
                / (task_counts[k] * len(trials))
                for k in sorted(task_counts)
            },
            "error_rate": 1 - sum(t.successful_requests for t in trials) / total,
            "median_p95_ms": median(t.client_p95_ms for t in trials),
            "estimated_cost_per_correct_task_usd": cost / correct
            if cost is not None and correct
            else None,
            "estimated_cost_per_successful_request_usd": cost
            / sum(t.successful_requests for t in trials)
            if cost is not None and sum(t.successful_requests for t in trials)
            else None,
        }

    a, b = summarize(baseline), summarize(candidate)
    if a["trial_count"] != b["trial_count"]:
        raise ValueError("trial counts differ")
    if compare_models and a["concurrency"] != b["concurrency"]:
        raise ValueError("model comparison requires matching concurrency")
    reasons = []
    if baseline.dataset_provenance == "representative" and not (
        baseline.dataset_source and baseline.dataset_source.strip()
    ):
        reasons.append("representative dataset source is missing")
    if baseline.dataset_provenance == "unknown" or (
        baseline.dataset_provenance == "synthetic" and not limits.allow_synthetic
    ):
        reasons.append("dataset provenance does not meet policy")
    for label, item in (("baseline", a), ("candidate", b)):
        if min(item["task_accuracy"].values()) < limits.min_task_accuracy:
            reasons.append(f"{label} task accuracy below minimum")
        if item["error_rate"] > limits.max_error_rate:
            reasons.append(f"{label} error rate exceeds maximum")
    if b["median_p95_ms"] > limits.max_p95_ms:
        reasons.append("candidate latency exceeds maximum")
    ac, bc = (
        a["estimated_cost_per_correct_task_usd"],
        b["estimated_cost_per_correct_task_usd"],
    )
    reduction = (ac - bc) / ac if ac is not None and ac > 0 and bc is not None else None
    if reduction is None or reduction < limits.min_cost_reduction:
        reasons.append("cost reduction is unavailable or below minimum")
    return {
        "comparison": "models" if compare_models else "configurations",
        "baseline_model": baseline.model,
        "candidate_model": candidate.model,
        "baseline": a,
        "candidate": b,
        "limits": limits.model_dump(),
        "estimated_cost_reduction": reduction,
        "rejection_reasons": reasons,
        "recommendation": "candidate" if not reasons else None,
        "execution_performed": False,
        "limits_of_evidence": "Rates and model revision are operator supplied. Synthetic results are exploratory.",
    }
