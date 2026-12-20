"""Evaluate fixed routing policies against paired, offline task outcomes."""

from __future__ import annotations

from math import ceil
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from yieldops.common.schemas import CostRateCard


class ModelOutcome(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    correct: bool
    latency_ms: float = Field(gt=0)


class RoutingTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1)
    difficulty: float = Field(ge=0, le=1)
    outcomes: dict[str, ModelOutcome]


class RoutingStudy(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    provenance: Literal["synthetic", "measured"]
    cheap_model: str
    strong_model: str
    difficulty_threshold: float = Field(ge=0, le=1)
    min_accuracy: float = Field(ge=0, le=1)
    max_p95_latency_ms: float = Field(gt=0)
    max_cost_per_correct_task_usd: float | None = Field(default=None, ge=0)
    min_cost_reduction_vs_strong: float | None = Field(default=None, ge=0, lt=1)
    rate_card: CostRateCard
    tasks: list[RoutingTask] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_pairs(self) -> RoutingStudy:
        models = {self.cheap_model, self.strong_model}
        if len(models) != 2 or not models.issubset(self.rate_card.rates_by_model):
            raise ValueError("two distinct models with configured rates are required")
        if len({task.task_id for task in self.tasks}) != len(self.tasks):
            raise ValueError("task IDs must be unique")
        if any(set(task.outcomes) != models for task in self.tasks):
            raise ValueError("each task must have exactly both model outcomes")
        return self


def evaluate_routing(study: RoutingStudy) -> dict[str, object]:
    """Compare fixed policies on the same tasks using supplied outcomes and rates."""
    policies = {}
    unit_costs: dict[str, float | None] = {}
    for policy in ("always_cheap", "always_strong", "threshold"):
        costs, latencies, correct, routes = 0.0, [], 0, {}
        for task in study.tasks:
            model = (
                study.cheap_model
                if policy == "always_cheap"
                or (
                    policy == "threshold"
                    and task.difficulty < study.difficulty_threshold
                )
                else study.strong_model
            )
            outcome = task.outcomes[model]
            rate = study.rate_card.rates_by_model[model]
            costs += (
                outcome.input_tokens * rate.input_usd_per_1k_tokens
                + outcome.output_tokens * rate.output_usd_per_1k_tokens
            ) / 1000
            latencies.append(outcome.latency_ms)
            correct += int(outcome.correct)
            routes[model] = routes.get(model, 0) + 1
        # Nearest-rank P95, including failed-quality tasks.
        p95 = sorted(latencies)[ceil(0.95 * len(latencies)) - 1]
        accuracy = correct / len(study.tasks)
        unit_costs[policy] = costs / correct if correct else None
        policies[policy] = {
            "accuracy": accuracy,
            "correct_tasks": correct,
            "p95_latency_ms": p95,
            "estimated_total_cost_usd": round(costs, 12),
            "estimated_cost_per_correct_task_usd": round(costs / correct, 12)
            if correct
            else None,
            "routes": routes,
            "feasible": accuracy >= study.min_accuracy
            and p95 <= study.max_p95_latency_ms,
        }
    baseline_cost = unit_costs["always_strong"]
    for name, result in policies.items():
        cost = unit_costs[name]
        reduction = (
            (baseline_cost - cost) / baseline_cost
            if baseline_cost and cost is not None
            else None
        )
        result["estimated_reduction_vs_strong"] = (
            round(reduction, 9) if reduction is not None else None
        )
        result["cost_constraint_passed"] = (
            cost is not None
            and (
                study.max_cost_per_correct_task_usd is None
                or cost <= study.max_cost_per_correct_task_usd
            )
            and (
                study.min_cost_reduction_vs_strong is None
                or (
                    reduction is not None
                    and reduction >= study.min_cost_reduction_vs_strong
                )
            )
        )
        result["feasible"] = result["feasible"] and result["cost_constraint_passed"]
    feasible = [
        name
        for name, result in policies.items()
        if result["feasible"]
        and result["estimated_cost_per_correct_task_usd"] is not None
    ]
    selected = (
        min(
            feasible,
            key=lambda name: unit_costs[name],
        )
        if feasible
        else None
    )
    selected_cost = unit_costs[selected] if selected else None
    savings = (
        (baseline_cost - selected_cost) / baseline_cost
        if baseline_cost and selected_cost is not None
        else None
    )
    return {
        "outcome_provenance": study.provenance,
        "cost_provenance": "estimated_from_supplied_token_rates",
        "task_count": len(study.tasks),
        "difficulty_threshold": study.difficulty_threshold,
        "min_accuracy": study.min_accuracy,
        "max_p95_latency_ms": study.max_p95_latency_ms,
        "max_cost_per_correct_task_usd": study.max_cost_per_correct_task_usd,
        "min_cost_reduction_vs_strong": study.min_cost_reduction_vs_strong,
        "policies": policies,
        "selected_policy": selected,
        "estimated_fractional_savings_vs_always_strong": (
            round(savings, 9) if savings is not None else None
        ),
        "baseline_meets_constraints": policies["always_strong"]["feasible"],
        "execution_performed": False,
    }
