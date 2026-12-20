import pytest
from pydantic import ValidationError

from yieldops.optimizer.routing import RoutingStudy, evaluate_routing


def study_data():
    return {
        "provenance": "synthetic",
        "cheap_model": "small",
        "strong_model": "large",
        "difficulty_threshold": 0.5,
        "min_accuracy": 1,
        "max_p95_latency_ms": 200,
        "rate_card": {
            "rates_by_model": {
                "small": {"input_usd_per_1k_tokens": 1, "output_usd_per_1k_tokens": 1},
                "large": {"input_usd_per_1k_tokens": 5, "output_usd_per_1k_tokens": 5},
            }
        },
        "tasks": [
            {
                "task_id": str(i),
                "difficulty": difficulty,
                "outcomes": {
                    "small": {
                        "input_tokens": 100,
                        "output_tokens": 100,
                        "correct": easy,
                        "latency_ms": 50,
                    },
                    "large": {
                        "input_tokens": 100,
                        "output_tokens": 100,
                        "correct": True,
                        "latency_ms": 150,
                    },
                },
            }
            for i, (difficulty, easy) in enumerate(((0.1, True), (0.8, False)))
        ],
    }


def test_routing_respects_quality_and_calculates_cost_per_correct_task():
    result = evaluate_routing(RoutingStudy.model_validate(study_data()))
    assert result["selected_policy"] == "threshold"
    assert result["policies"]["threshold"][
        "estimated_cost_per_correct_task_usd"
    ] == pytest.approx(0.6)
    assert not result["policies"]["always_cheap"]["feasible"]
    assert result["execution_performed"] is False
    assert result["estimated_fractional_savings_vs_always_strong"] == 0.4
    assert result["baseline_meets_constraints"] is True


def test_rejects_unpaired_outcomes_and_duplicate_tasks():
    data = study_data()
    del data["tasks"][0]["outcomes"]["small"]
    with pytest.raises(ValidationError):
        RoutingStudy.model_validate(data)
    data = study_data()
    data["tasks"][1]["task_id"] = "0"
    with pytest.raises(ValidationError):
        RoutingStudy.model_validate(data)


def test_withholds_when_no_policy_meets_constraints():
    data = study_data()
    data["max_p95_latency_ms"] = 10
    assert (
        evaluate_routing(RoutingStudy.model_validate(data))["selected_policy"] is None
    )


def test_routing_enforces_explicit_cost_constraints():
    data = study_data() | {
        "max_cost_per_correct_task_usd": 0.7,
        "min_cost_reduction_vs_strong": 0.3,
    }
    result = evaluate_routing(RoutingStudy.model_validate(data))
    assert result["selected_policy"] == "threshold"
    assert result["policies"]["threshold"][
        "estimated_reduction_vs_strong"
    ] == pytest.approx(0.4)
    assert not result["baseline_meets_constraints"]
    data["min_cost_reduction_vs_strong"] = 0.5
    assert (
        evaluate_routing(RoutingStudy.model_validate(data))["selected_policy"] is None
    )


def test_zero_cost_baseline_cannot_prove_fractional_savings():
    data = study_data() | {"min_cost_reduction_vs_strong": 0.1}
    for rate in data["rate_card"]["rates_by_model"].values():
        rate["input_usd_per_1k_tokens"] = 0
        rate["output_usd_per_1k_tokens"] = 0
    result = evaluate_routing(RoutingStudy.model_validate(data))
    assert result["selected_policy"] is None
    assert result["estimated_fractional_savings_vs_always_strong"] is None
