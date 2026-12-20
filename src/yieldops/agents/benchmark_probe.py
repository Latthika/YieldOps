"""Run bounded, isolated simulator benchmarks for agent tool demonstrations."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from statistics import mean
from time import perf_counter

from pydantic import BaseModel, ConfigDict, Field

from yieldops.common.schemas import InferenceRequest, TaskCategory
from yieldops.inference.simulator import SimulatedInferenceBackend
from yieldops.workload.generator import nearest_rank


class SimulatorBenchmark(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_count: int = Field(default=10, ge=1, le=100)
    concurrency: int = Field(default=1, ge=1, le=4)


class SimulatedServingConfig(BaseModel):
    """Explicit synthetic timing parameters for an isolated experiment."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    base_ttft_ms: float = Field(default=20, ge=0, le=10_000)
    tpot_ms: float = Field(default=10, ge=0, le=1_000)


class SimulatedComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_count: int = Field(default=10, ge=1, le=100)
    concurrency: int = Field(default=1, ge=1, le=4)
    baseline: SimulatedServingConfig
    candidate: SimulatedServingConfig


def run_simulated_comparison(config: SimulatedComparison) -> dict[str, object]:
    """Compare identical synthetic requests without changing a serving backend."""

    def measure(settings: SimulatedServingConfig) -> dict[str, float | int]:
        backend = SimulatedInferenceBackend(
            base_ttft_ms=settings.base_ttft_ms, tpot_ms=settings.tpot_ms
        )

        def invoke(index: int) -> tuple[bool, float]:
            request = InferenceRequest(
                prompt=f"Classify synthetic example {index}",
                task_category=TaskCategory.CLASSIFICATION,
            )
            telemetry = backend.infer(request).telemetry
            if telemetry.end_to_end_latency_ms is None:
                raise RuntimeError("simulator omitted latency")
            return telemetry.success, telemetry.end_to_end_latency_ms

        with ThreadPoolExecutor(max_workers=config.concurrency) as executor:
            rows = list(executor.map(invoke, range(config.request_count)))
        latencies = [latency for _, latency in rows]
        return {
            "request_count": len(rows),
            "successful_requests": sum(success for success, _ in rows),
            "simulated_mean_latency_ms": mean(latencies),
            "simulated_p95_latency_ms": nearest_rank(latencies, 0.95),
        }

    baseline = measure(config.baseline)
    candidate = measure(config.candidate)
    return {
        "backend": "simulated",
        "metric_provenance": "simulated",
        "baseline": baseline,
        "candidate": candidate,
        "simulated_p95_delta_ms": candidate["simulated_p95_latency_ms"]
        - baseline["simulated_p95_latency_ms"],
        "usable_for_model_quality_or_capacity": False,
        "execution_performed": False,
    }


def run_simulator_benchmark(config: SimulatorBenchmark) -> dict[str, object]:
    """Exercise a fresh simulator without external services or infrastructure access."""
    backend = SimulatedInferenceBackend()

    def invoke(index: int) -> float:
        request = InferenceRequest(
            prompt=f"Classify synthetic example {index}",
            task_category=TaskCategory.CLASSIFICATION,
        )
        start = perf_counter()
        response = backend.infer(request)
        if not response.telemetry.success:
            raise RuntimeError("simulator request failed")
        return (perf_counter() - start) * 1000

    started = perf_counter()
    with ThreadPoolExecutor(max_workers=config.concurrency) as executor:
        latencies = list(executor.map(invoke, range(config.request_count)))
    elapsed = perf_counter() - started
    return {
        "backend": "simulated",
        "client_timing_provenance": "measured",
        "backend_timing_provenance": "simulated",
        "successful_requests": len(latencies),
        "concurrency": config.concurrency,
        "in_process_p95_ms": nearest_rank(latencies, 0.95),
        "in_process_requests_per_second": len(latencies) / elapsed,
        "infrastructure_changed": False,
        "usable_for_model_quality_or_capacity": False,
    }
