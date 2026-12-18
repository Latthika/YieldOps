"""Tests for the reproducible concurrency comparison runner."""

import asyncio

import httpx

from scripts.run_concurrency_experiment import run_experiment


def test_concurrency_experiment_runs_each_limit_and_summarizes_trials() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/telemetry/summary":
            return httpx.Response(200, json={"request_count": 2})
        return httpx.Response(
            200,
            json={
                "telemetry": {
                    "ttft_ms": 20.0,
                    "tpot_ms": 8.0,
                    "end_to_end_latency_ms": 36.0,
                    "output_tokens_per_second": 55.0,
                    "input_tokens": 10,
                    "output_tokens": 2,
                    "provenance": "measured",
                    "token_count_provenance": "measured",
                    "task_category": "classification",
                    "model_name": "test-model",
                }
            },
        )

    result = asyncio.run(
        run_experiment(
            "http://test",
            model_name="test-model",
            requests_per_trial=2,
            concurrency_limits=(1, 2),
            repetitions=1,
            pattern="classification",
            seed=42,
            max_output_tokens=8,
            temperature=0.2,
            top_p=1.0,
            transport_factory=lambda: httpx.MockTransport(handler),
        )
    )

    assert len(result["trials"]) == 2
    assert [row["concurrency_limit"] for row in result["summary"]] == [1, 2]
    assert all(row["successful_requests"] == 2 for row in result["summary"])
