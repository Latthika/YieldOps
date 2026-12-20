import pytest

from yieldops.optimizer.concurrency import SweepConstraints, analyze_concurrency_sweep


def _benchmark():
    return {
        "experiment": "fixture",
        "configuration": {
            "model_name": "model-a",
            "max_output_tokens": 16,
            "temperature": 0.0,
            "top_p": 1.0,
        },
        "summary": [
            {
                "concurrency_limit": 1,
                "trial_count": 1,
                "requested_requests": 24,
                "successful_requests": 24,
                "median_client_p95_ms": 200,
                "median_requests_per_second": 5,
            },
            {
                "concurrency_limit": 2,
                "trial_count": 1,
                "requested_requests": 24,
                "successful_requests": 24,
                "median_client_p95_ms": 250,
                "median_requests_per_second": 9,
            },
        ],
        "trials": [
            {
                "concurrency_limit": concurrency,
                "workload": {
                    "requested": 24,
                    "successful_http_requests": 24,
                    "client_http_latency_ms": {"provenance": "measured"},
                },
            }
            for concurrency in (1, 2)
        ],
    }


def _quality(concurrency=1):
    return {
        "model_name": "model-a",
        "quality_dataset_provenance": "representative",
        "quality_metric_provenance": "measured",
        "request_failure_count": 0,
        "request_parameters": {
            "concurrency": concurrency,
            "max_output_tokens": 16,
            "temperature": 0.0,
            "top_p": 1.0,
        },
        "metrics": {"accuracy": 0.9, "macro_f1": 0.88, "sample_count": 24},
    }


def _constraints():
    return SweepConstraints(
        max_client_p95_ms=300,
        min_quality_accuracy=0.85,
        max_error_rate=0.02,
    )


def test_selects_only_candidates_with_matching_quality_and_performance_evidence():
    result = analyze_concurrency_sweep(_benchmark(), _quality(), _constraints())
    assert result["selected_candidate"]["candidate_id"] == "concurrency-1"
    assert result["candidates"][0]["quality_config_match"] is True
    assert result["candidates"][1]["quality_config_match"] is False
    assert "concurrency" in result["candidates"][1]["rejection_reasons"][0]
    assert result["measured_performance_pareto_front"] == [
        "concurrency-1",
        "concurrency-2",
    ]


def test_withholds_when_quality_artifact_settings_do_not_match_any_candidate():
    mismatched = _quality()
    mismatched["request_parameters"]["max_output_tokens"] = 12
    result = analyze_concurrency_sweep(_benchmark(), mismatched, _constraints())
    assert result["selected_candidate"] is None
    assert result["recommendation_status"] == "withheld_no_feasible_candidate"
    assert all(
        candidate["quality_evidence"] is None for candidate in result["candidates"]
    )


def test_synthetic_quality_requires_explicit_permission():
    quality = _quality()
    quality["quality_dataset_provenance"] = "synthetic"
    result = analyze_concurrency_sweep(_benchmark(), quality, _constraints())
    assert result["selected_candidate"] is None
    permissive = SweepConstraints(
        max_client_p95_ms=300,
        min_quality_accuracy=0.85,
        max_error_rate=0.02,
        allow_synthetic_quality=True,
    )
    assert analyze_concurrency_sweep(_benchmark(), quality, permissive)[
        "selected_candidate"
    ]


def test_rejects_summaries_that_disagree_with_measured_trial_counts():
    benchmark = _benchmark()
    benchmark["summary"][0]["requested_requests"] = 25
    with pytest.raises(ValueError, match="totals do not match"):
        analyze_concurrency_sweep(benchmark, _quality(), _constraints())


def test_matches_each_candidate_to_its_own_quality_report():
    result = analyze_concurrency_sweep(
        _benchmark(), [_quality(1), _quality(2)], _constraints()
    )
    assert all(candidate["quality_config_match"] for candidate in result["candidates"])
    assert result["selected_candidate"]["candidate_id"] == "concurrency-2"


def test_rejects_ambiguous_or_different_served_model_evidence():
    wrong = _quality()
    wrong["served_models"] = ["different-model"]
    result = analyze_concurrency_sweep(_benchmark(), wrong, _constraints())
    assert result["selected_candidate"] is None
    result = analyze_concurrency_sweep(
        _benchmark(), [_quality(), _quality()], _constraints()
    )
    assert result["selected_candidate"] is None
    assert "ambiguous" in result["candidates"][0]["rejection_reasons"][0]
