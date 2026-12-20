from copy import deepcopy

import pytest
from pydantic import ValidationError

from yieldops.optimizer.task_comparison import (
    TaskLimits,
    TaskReport,
    compare_task_reports,
)


def report(seconds, correct=2, rate=3600):
    groups = {
        key: {"count": 2, "correct": correct, "failed": 0}
        for key in ("structured_extraction", "summarization", "question_answering")
    }
    return {
        "model": "fixture",
        "model_revision": "revision",
        "performance_provenance": "measured",
        "quality_metric_provenance": "measured",
        "dataset_sha256": "a" * 64,
        "dataset_provenance": "synthetic",
        "generation_settings": {"temperature": 0},
        "correctness_rules": {"summary": 0.7},
        "prompt_format": "direct",
        "cost_assumptions": {"hourly_usd": rate},
        "results": [
            {
                "concurrency": 1,
                "trials": [
                    {
                        "requests": 6,
                        "successful_requests": 6,
                        "correct_tasks": correct * 3,
                        "elapsed_seconds": seconds,
                        "requests_per_second": 6 / seconds,
                        "client_p95_ms": 100,
                        "tasks": groups,
                    }
                ],
            }
        ],
    }


def limits(**overrides):
    return TaskLimits.model_validate(
        {
            "min_task_accuracy": 0.8,
            "max_p95_ms": 200,
            "max_error_rate": 0.01,
            "min_cost_reduction": 0.1,
            "allow_synthetic": True,
        }
        | overrides
    )


def test_candidate_requires_cost_quality_and_policy():
    baseline = TaskReport.model_validate(report(10))
    candidate = TaskReport.model_validate(report(8))
    result = compare_task_reports(baseline, candidate, limits())
    assert result["estimated_cost_reduction"] == pytest.approx(0.2)
    assert result["recommendation"] == "candidate"
    assert result["execution_performed"] is False
    assert (
        compare_task_reports(baseline, candidate, limits(allow_synthetic=False))[
            "recommendation"
        ]
        is None
    )
    low = TaskReport.model_validate(report(8, correct=0))
    assert compare_task_reports(baseline, low, limits())["recommendation"] is None


def test_missing_rate_and_mismatched_evidence_rejected():
    baseline = TaskReport.model_validate(report(10, rate=None))
    candidate = TaskReport.model_validate(report(8, rate=None))
    assert compare_task_reports(baseline, candidate, limits())["recommendation"] is None
    changed = report(8, rate=None) | {"model_revision": "different"}
    with pytest.raises(ValueError, match="model_revision"):
        compare_task_reports(baseline, TaskReport.model_validate(changed), limits())


def test_inconsistent_counts_rejected():
    broken = deepcopy(report(8))
    broken["results"][0]["trials"][0]["correct_tasks"] = 1
    with pytest.raises(ValueError, match="inconsistent"):
        compare_task_reports(
            TaskReport.model_validate(report(10)),
            TaskReport.model_validate(broken),
            limits(),
        )


def test_nonfinite_limits_rejected():
    with pytest.raises(ValidationError):
        limits(max_p95_ms=float("nan"))


def test_simulated_evidence_rejected():
    baseline = TaskReport.model_validate(report(10))
    candidate = TaskReport.model_validate(
        report(8) | {"performance_provenance": "simulated"}
    )
    with pytest.raises(ValueError, match="measured"):
        compare_task_reports(baseline, candidate, limits())


def model_report(seconds, model, concurrency=1):
    payload = report(seconds)
    payload.update(
        model=model,
        model_revision=f"{model}-revision",
        environment={
            "hardware": "fixture-device",
            "serving_engine": "fixture-engine",
            "allocation": "one-device",
        },
    )
    payload["cost_assumptions"]["rate_source"] = "fixture rate"
    payload["results"][0]["concurrency"] = concurrency
    return payload


def test_model_comparison_requires_explicit_opt_in_and_matched_environment():
    baseline = TaskReport.model_validate(model_report(10, "baseline"))
    candidate = TaskReport.model_validate(model_report(8, "candidate"))
    with pytest.raises(ValueError, match="model"):
        compare_task_reports(baseline, candidate, limits())
    result = compare_task_reports(baseline, candidate, limits(), compare_models=True)
    assert result["recommendation"] == "candidate"
    assert result["estimated_cost_reduction"] == pytest.approx(0.2)
    assert result["comparison"] == "models"
    candidate.environment["hardware"] = "different"
    with pytest.raises(ValueError, match="hardware"):
        compare_task_reports(baseline, candidate, limits(), compare_models=True)


@pytest.mark.parametrize(
    "mismatch", ["concurrency", "rate_source", "missing_environment"]
)
def test_model_comparison_rejects_unmatched_conditions(mismatch):
    baseline = model_report(10, "baseline")
    candidate = model_report(8, "candidate")
    if mismatch == "concurrency":
        candidate["results"][0]["concurrency"] = 2
    elif mismatch == "rate_source":
        candidate["cost_assumptions"]["rate_source"] = "different"
    else:
        candidate.pop("environment")
    with pytest.raises(ValueError):
        compare_task_reports(
            TaskReport.model_validate(baseline),
            TaskReport.model_validate(candidate),
            limits(),
            compare_models=True,
        )


def test_model_comparison_still_enforces_quality():
    candidate = model_report(8, "candidate")
    candidate["results"][0]["trials"][0]["correct_tasks"] = 0
    for group in candidate["results"][0]["trials"][0]["tasks"].values():
        group["correct"] = 0
    result = compare_task_reports(
        TaskReport.model_validate(model_report(10, "baseline")),
        TaskReport.model_validate(candidate),
        limits(),
        compare_models=True,
    )
    assert result["recommendation"] is None


def test_comparison_rejects_different_warmup_counts():
    baseline = TaskReport.model_validate(report(10) | {"warmup_requests": 1})
    candidate = TaskReport.model_validate(report(8) | {"warmup_requests": 0})
    with pytest.raises(ValueError, match="warmup_requests"):
        compare_task_reports(baseline, candidate, limits())
