import pytest
from fastapi.testclient import TestClient

from yieldops.api import main
from yieldops.telemetry.tracing import Tracing


def test_agent_spans_follow_request_and_resume_without_sensitive_content(monkeypatch):
    pytest.importorskip("opentelemetry.sdk")
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracing = Tracing(provider.get_tracer("test"), provider)
    monkeypatch.setattr(main, "tracing", tracing)
    for middleware in main.app.user_middleware:
        if middleware.cls.__name__ == "TracingMiddleware":
            monkeypatch.setitem(middleware.kwargs, "tracing", tracing)
    monkeypatch.setattr(main.app, "middleware_stack", None)
    payload = {
        "objective": "maximize_throughput",
        "constraints": {
            "max_p95_latency_ms": 200,
            "min_quality_accuracy": 0.8,
            "max_error_rate": 0.02,
        },
        "candidates": [
            {
                "candidate_id": "private-candidate",
                "model_name": "private-model",
                "concurrency": 1,
                "p95_latency_ms": 100,
                "p95_latency_provenance": "measured",
                "throughput_requests_per_second": 10,
                "throughput_provenance": "measured",
                "success_rate": 1,
                "reliability_provenance": "measured",
                "quality_accuracy": 0.9,
                "quality_macro_f1": 0.9,
                "quality_sample_count": 20,
                "quality_dataset_id": "private-dataset",
                "quality_dataset_provenance": "representative",
                "quality_metric_provenance": "measured",
            }
        ],
    }
    try:
        with TestClient(main.app) as client:
            response = client.post("/v1/agents/optimization/assess", json=payload)
            assert response.status_code == 200, response.text
            result = response.json()
            approved = client.post(
                f"/v1/agents/optimization/{result['thread_id']}/approval",
                json={
                    "approval_token": result["approval_token"],
                    "decision": {"approved": True, "reviewer": "private-reviewer"},
                },
            )
            assert approved.status_code == 200, approved.text
        spans = exporter.get_finished_spans()
        assessment = next(
            span for span in spans if span.name == "POST /v1/agents/optimization/assess"
        )
        nodes = [span for span in spans if span.name.startswith("agent.")]
        assert len(nodes) == 6
        assert all(
            span.parent.span_id == assessment.context.span_id
            for span in nodes
            if span.context.trace_id == assessment.context.trace_id
        )
        assert (
            sum(span.context.trace_id == assessment.context.trace_id for span in nodes)
            == 5
        )
        assert any(
            span.attributes["yieldops.agent.outcome"] == "awaiting_approval"
            for span in nodes
        )
        assert "private-" not in repr([dict(span.attributes) for span in spans])
    finally:
        provider.shutdown()
        monkeypatch.setattr(main.app, "middleware_stack", None)
