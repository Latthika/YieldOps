"""Tests for synthetic workload helpers."""

import asyncio
import json

import httpx
import pytest

from yieldops.workload.generator import nearest_rank, run_workload


def test_nearest_rank_percentiles() -> None:
    assert nearest_rank([4.0, 1.0, 3.0, 2.0], 0.50) == 2.0
    assert nearest_rank([4.0, 1.0, 3.0, 2.0], 0.95) == 4.0


def test_nearest_rank_handles_empty_samples_and_invalid_percentiles() -> None:
    assert nearest_rank([], 0.95) is None
    with pytest.raises(ValueError, match="percentile"):
        nearest_rank([1.0], 0)


def test_workload_runner_reports_client_and_backend_measurements_separately() -> None:
    submitted_payloads = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/telemetry/summary":
            assert request.headers["Authorization"] == "Bearer telemetry-key"
            return httpx.Response(
                200, json={"request_count": 3, "provenance": "simulated"}
            )
        assert request.headers["Authorization"] == "Bearer test-client-key"
        submitted_payloads.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "telemetry": {
                    "end_to_end_latency_ms": 35.0,
                    "ttft_ms": 20.0,
                    "tpot_ms": 10.0,
                    "output_tokens_per_second": 57.0,
                    "input_tokens": 12,
                    "output_tokens": 9,
                    "provenance": "simulated",
                    "token_count_provenance": "simulated",
                    "task_category": "classification",
                    "model_name": "yieldops-simulator",
                }
            },
        )

    report = asyncio.run(
        run_workload(
            "http://test",
            request_count=3,
            concurrency=2,
            pattern="classification",
            seed=3,
            model_name="mlx-community/demo-4bit",
            max_output_tokens=7,
            temperature=0.0,
            top_p=0.8,
            transport=httpx.MockTransport(handler),
            api_key="test-client-key",
            telemetry_api_key="telemetry-key",
        )
    )

    assert report["successful_http_requests"] == 3
    assert report["success_rate"] == 1
    assert report["task_category_counts"] == {"classification": 3}
    assert report["model_name"] == "mlx-community/demo-4bit"
    assert report["server_inference_metrics"]["ttft_ms"]["sample_count"] == 3
    assert report["server_inference_metrics"]["ttft_ms"]["provenance_counts"] == {
        "simulated": 3
    }
    assert report["token_count_provenance_counts"] == {"simulated": 3}
    assert report["server_inference_metrics"]["input_tokens"]["p50"] == 12
    assert report["server_inference_metrics"]["output_tokens"]["p50"] == 9
    assert len(submitted_payloads) == 3
    assert {payload["model_name"] for payload in submitted_payloads} == {
        "mlx-community/demo-4bit"
    }
    assert {payload["max_output_tokens"] for payload in submitted_payloads} == {7}
    assert {payload["temperature"] for payload in submitted_payloads} == {0.0}
    assert {payload["top_p"] for payload in submitted_payloads} == {0.8}
    assert report["client_http_latency_ms"]["provenance"] == "measured"
    assert report["server_inference_latency_ms"]["provenance_counts"] == {
        "simulated": 3
    }
    assert report["server_inference_latency_ms"]["p50"] == 35
