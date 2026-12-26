import numpy as np
import pytest

from yieldops.evaluation import b2_statistics as stats


@pytest.mark.parametrize(
    ("lo", "hi", "expected"),
    [
        (0.01, 0.03, "BETTER"),
        (0, 0.02, "GOOD ENOUGH"),
        (-0.019, 0, "GOOD ENOUGH"),
        (-0.02, 0.03, "NO CLEAR ANSWER"),
        (-0.04, -0.02, "NO CLEAR ANSWER"),
        (-0.04, -0.021, "NOT GOOD ENOUGH"),
    ],
)
def test_decisions(lo, hi, expected):
    assert stats.decision(lo, hi) == expected


def test_paired_strata_and_determinism():
    y = np.array([0, 1, 1, 2, 2, 2])
    draws = stats.stratified_indices(y, 3, 32)
    assert np.array_equal(draws, stats.stratified_indices(y, 3, 32))
    assert np.array_equal(y[draws], np.tile(y, (32, 1)))
    assert np.all(draws[:, 0] == 0)
    with pytest.raises(ValueError, match="support"):
        stats.stratified_indices(y, 4, 2)
    deltas, bounds = stats.intervals(y, y, y, 3, 32)
    assert not deltas.any() and not bounds.any()
    deltas, bounds = stats.intervals(y, y, np.full_like(y, -1), 3, 32)
    assert np.all(deltas == 1) and np.all(bounds == 1)


def test_operational_metrics_and_sensitivity():
    truth = dict(zip("abcdef", ["x", "x", "x", "y", "y", "y"], strict=True))

    def valid(label):
        return {"status": "valid", "label": label}

    a = {
        "a": valid("x"),
        "b": valid("y"),
        "c": {"status": "invalid"},
        "d": valid("y"),
        "e": {"status": "failed"},
    }
    b = {
        "a": valid("x"),
        "b": valid("x"),
        "c": {"status": "uncertain"},
        "d": {"status": "invalid"},
        "e": valid("x"),
    }
    result = stats.evaluate(truth, a, b, ["x", "y"], expected_count=6)
    assert result["denominator"] == 6
    assert result["classical"]["accuracy"] == result["claude"]["accuracy"] == 2 / 6
    assert result["classical"]["macro_f1"] == pytest.approx((0.5 + 0.4) / 2)
    assert result["claude"]["macro_f1"] == pytest.approx((4 / 6) / 2)
    assert result["paired_counts"] == {
        "both_correct": 1,
        "classical_only": 1,
        "claude_only": 1,
        "both_incorrect": 3,
    }
    assert result["classical"]["outcomes"] == {
        "valid": 3,
        "invalid": 1,
        "failed": 1,
        "uncertain": 0,
        "missing": 1,
    }
    assert result["evidence"] == "incomplete_operational"
    assert result["complete_pairs"]["count"] == 3
    assert result["mcnemar_p"] == 1
    assert result["perfect_router"]["accuracy"] == 0.5
    assert result["perfect_router"]["unresolved_optimistic_accuracy"] == 5 / 6
    assert result["hypothetical_accuracy_difference_pp"] == {
        "all_unresolved_correct": -100 / 6,
        "classical_worst": -200 / 6,
        "classical_best": 100 / 6,
    }


def test_exact_mcnemar():
    assert stats.mcnemar(0, 0) == 1
    assert stats.mcnemar(4, 0) == 0.125
    assert stats.mcnemar(1, 4) == 0.375
