import pytest

from yieldops.evaluation.paired_accuracy import paired_accuracy
from yieldops.evaluation.quality_routing import Outcome, summarize


def test_fixed_label_bootstrap_omission_explains_legacy_problem():
    # A perfect two-class sample loses a class when an example is resampled.
    full = summarize(["a", "b"], [Outcome("a", 1), Outcome("b", 1)], ("a", "b"))
    resampled = summarize(["a", "a"], [Outcome("a", 1), Outcome("a", 1)], ("a", "b"))
    assert full["macro_f1"] == 1
    assert resampled["macro_f1"] == 0.5  # absent b contributes zero


def test_paired_report_never_emits_macro_f1_intervals():
    result = paired_accuracy(["a", "b"], ["a", None], [None, "b"], seed=42)
    assert result["first_only_correct"] == result["second_only_correct"] == 1
    assert result["exact_mcnemar_two_sided_p"] == 1
    assert "macro_f1" not in str(result)


def test_exact_mcnemar_and_identical_predictions():
    result = paired_accuracy(["a"] * 5, ["a"] * 5, [None] * 5, seed=2)
    assert result["exact_mcnemar_two_sided_p"] == pytest.approx(0.0625)
    same = paired_accuracy(["a"], ["a"], ["a"], seed=1)
    assert same["paired_accuracy_percentile_95"] == [0, 0]
    assert same["exact_mcnemar_two_sided_p"] == 1
    with pytest.raises(ValueError):
        paired_accuracy(["a"], [], [], seed=1)
