import pytest
from pydantic import ValidationError

from yieldops.agents.benchmark_probe import (
    SimulatedComparison,
    SimulatedServingConfig,
    SimulatorBenchmark,
    run_simulated_comparison,
    run_simulator_benchmark,
)


def test_bounded_probe_labels_simulated_evidence():
    result = run_simulator_benchmark(SimulatorBenchmark(request_count=8, concurrency=2))
    assert result["successful_requests"] == 8
    assert result["backend_timing_provenance"] == "simulated"
    assert result["usable_for_model_quality_or_capacity"] is False
    assert result["infrastructure_changed"] is False


def test_probe_rejects_unbounded_requests():
    with pytest.raises(ValidationError):
        SimulatorBenchmark(request_count=101)
    with pytest.raises(ValidationError):
        SimulatorBenchmark(concurrency=5)


def test_comparison_uses_explicit_simulated_parameters():
    config = SimulatedComparison(
        request_count=8,
        concurrency=2,
        baseline=SimulatedServingConfig(base_ttft_ms=50, tpot_ms=10),
        candidate=SimulatedServingConfig(base_ttft_ms=30, tpot_ms=5),
    )
    result = run_simulated_comparison(config)
    assert result["baseline"]["successful_requests"] == 8
    assert result["candidate"]["successful_requests"] == 8
    # The simulator emits two output tokens, so TPOT contributes once.
    assert result["simulated_p95_delta_ms"] == pytest.approx(-25)
    assert result["metric_provenance"] == "simulated"
    assert result["usable_for_model_quality_or_capacity"] is False
    assert result["execution_performed"] is False


def test_comparison_rejects_unsafe_parameters():
    with pytest.raises(ValidationError):
        SimulatedServingConfig(tpot_ms=float("nan"))
    with pytest.raises(ValidationError):
        SimulatedServingConfig(base_ttft_ms=10_001)
    with pytest.raises(ValidationError):
        SimulatedComparison(
            request_count=101,
            baseline=SimulatedServingConfig(),
            candidate=SimulatedServingConfig(),
        )
