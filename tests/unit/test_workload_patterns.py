import pytest

from yieldops.workload.patterns import (
    PatternThresholds,
    classify_minute_counts,
    classify_pattern,
)


def test_classifies_steady_bursty_and_insufficient_samples():
    assert classify_pattern([10] * 5)["pattern"] == "steady"
    assert classify_pattern([0, 0, 0, 0, 10])["pattern"] == "bursty"
    assert classify_pattern([0] * 5)["pattern"] == "insufficient_data"
    assert classify_pattern([1, 2])["pattern"] == "insufficient_data"


def test_custom_threshold_and_negative_counts():
    result = classify_pattern(
        [1, 2, 3], PatternThresholds(minimum_buckets=3, burst_peak_to_mean=1.4)
    )
    assert result["pattern"] == "bursty"
    with pytest.raises(ValueError):
        classify_pattern([1, -1])


def test_missing_minutes_are_zero_filled():
    result = classify_minute_counts(
        {
            "2026-01-01T00:00:00+00:00": 10,
            "2026-01-01T00:04:00+00:00": 10,
        }
    )
    assert result["bucket_count"] == 5
    assert result["pattern"] == "bursty"
