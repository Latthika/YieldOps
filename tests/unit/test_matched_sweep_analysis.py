import pytest

from yieldops.optimizer.matched_sweep import (
    MatchedConstraints,
    MatchedReport,
    evaluate_matched_sweep,
)


def report(concurrency=1, correct=5):
    return MatchedReport(
        model="model",
        model_revision="revision",
        dataset="fixture",
        dataset_provenance="synthetic",
        configuration={"concurrency": concurrency, "temperature": 0},
        trials=[
            {
                "requests": 24,
                "successful": 24,
                "requests_per_second": 10 * concurrency,
                "client_p95_ms": 100,
                "quality": {"sample_count": 24, "correct_count": correct},
            }
        ],
    )


def test_matched_gate_rejects_low_quality_and_synthetic_by_default():
    limits = MatchedConstraints(
        min_accuracy=0.8, max_client_p95_ms=200, max_error_rate=0
    )
    result = evaluate_matched_sweep([report()], limits)
    assert result["selected_candidate"] is None
    assert len(result["candidates"][0]["rejection_reasons"]) == 2


def test_matched_gate_selects_feasible_and_rejects_mismatched_settings():
    limits = MatchedConstraints(
        min_accuracy=0.8, max_client_p95_ms=200, max_error_rate=0, allow_synthetic=True
    )
    result = evaluate_matched_sweep([report(1, 24), report(2, 24)], limits)
    assert result["selected_candidate"]["concurrency"] == 2
    changed = report(2, 24)
    changed.configuration["temperature"] = 1
    with pytest.raises(ValueError, match="match"):
        evaluate_matched_sweep([report(), changed], limits)
