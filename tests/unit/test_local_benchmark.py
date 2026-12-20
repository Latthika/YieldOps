import json

import httpx
import pytest
from pydantic import ValidationError

from yieldops.agents.local_benchmark import LocalBenchmarkRequest, run_local_benchmark


def test_local_benchmark_disabled_and_rejects_nonlocal_configuration(monkeypatch):
    monkeypatch.delenv("YIELDOPS_BENCHMARK_BASE_URL", raising=False)
    monkeypatch.delenv("YIELDOPS_BENCHMARK_MODEL", raising=False)
    assert run_local_benchmark(LocalBenchmarkRequest())["status"] == "rejected"
    for url in (
        "https://example.com/v1",
        "http://localhost/v1",
        "http://127.0.0.1@evil.example/v1",
        "http://127.0.0.1/v1?redirect=1",
    ):
        monkeypatch.setenv("YIELDOPS_BENCHMARK_BASE_URL", url)
        monkeypatch.setenv("YIELDOPS_BENCHMARK_MODEL", "fixture")
        assert run_local_benchmark(LocalBenchmarkRequest())["status"] == "rejected"
    with pytest.raises(ValidationError):
        LocalBenchmarkRequest(repetitions=4)
    with pytest.raises(ValidationError):
        LocalBenchmarkRequest(url="http://127.0.0.1/v1")


def test_local_benchmark_scores_streamed_responses_without_retaining_text(monkeypatch):
    monkeypatch.setenv("YIELDOPS_BENCHMARK_BASE_URL", "http://127.0.0.1:1234/v1")
    monkeypatch.setenv("YIELDOPS_BENCHMARK_MODEL", "fixture")
    calls = []

    def handle(request):
        body = json.loads(request.content)
        calls.append(body)
        prompt = body["messages"][0]["content"]
        label = next(
            label
            for text, label in (
                ("sign in", "account_access"),
                ("charged twice", "billing"),
                ("product guide", "general"),
                ("crashes", "technical_support"),
            )
            if text in prompt
        )
        event = {"model": "fixture", "choices": [{"delta": {"content": label}}]}
        return httpx.Response(
            200, text=f"data: {json.dumps(event)}\n\ndata: [DONE]\n\n"
        )

    real_client = httpx.Client
    monkeypatch.setattr(
        "yieldops.agents.local_benchmark.httpx.Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs),
    )
    result = run_local_benchmark(LocalBenchmarkRequest(repetitions=2, concurrency=2))
    assert len(calls) == 8
    assert result["quality"]["accuracy"] == 1
    assert result["successful_requests"] == 8
    assert result["dataset_provenance"] == "synthetic"
    assert result["usable_for_production_recommendation"] is False
    assert result["execution_performed"] is False
    assert "messages" not in result


def test_local_benchmark_counts_backend_errors_as_incorrect(monkeypatch):
    monkeypatch.setenv("YIELDOPS_BENCHMARK_BASE_URL", "http://127.0.0.1:1234/v1")
    monkeypatch.setenv("YIELDOPS_BENCHMARK_MODEL", "fixture")
    real_client = httpx.Client
    monkeypatch.setattr(
        "yieldops.agents.local_benchmark.httpx.Client",
        lambda **kwargs: real_client(
            transport=httpx.MockTransport(lambda _: httpx.Response(503)), **kwargs
        ),
    )
    result = run_local_benchmark(LocalBenchmarkRequest())
    assert result["failed_requests"] == 4
    assert result["quality"]["accuracy"] == 0
    assert result["p95_latency_ms"] is None
    assert result["performance_provenance"] == "unknown"
