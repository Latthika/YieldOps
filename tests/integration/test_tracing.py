import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import pytest
from fastapi.testclient import TestClient

from yieldops.api import main
from yieldops.inference.openai_compatible import OpenAICompatibleBackend
from yieldops.telemetry.tracing import Tracing


@pytest.fixture
def traced_app(monkeypatch):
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
    monkeypatch.setattr(main.app, "middleware_stack", None)
    # Middleware receives the same tracing object when the stack is built.
    for middleware in main.app.user_middleware:
        if middleware.cls.__name__ == "TracingMiddleware":
            monkeypatch.setitem(middleware.kwargs, "tracing", tracing)
    yield tracing, exporter
    provider.shutdown()
    monkeypatch.setattr(main.app, "middleware_stack", None)


def test_request_and_inference_spans_exclude_content(traced_app):
    _, exporter = traced_app
    response = TestClient(main.app).post(
        "/v1/inference", json={"prompt": "private prompt", "model_name": "demo"}
    )
    assert response.status_code == 200
    spans = exporter.get_finished_spans()
    by_name = {span.name: span for span in spans}
    parent = by_name["POST /v1/inference"]
    child = by_name["inference"]
    assert child.parent.span_id == parent.context.span_id
    assert parent.attributes["http.response.status_code"] == 200
    assert child.attributes["yieldops.outcome"] == "success"
    assert "private prompt" not in repr([dict(span.attributes) for span in spans])


def test_backend_propagates_trace_context_without_prompt_attributes(
    traced_app, monkeypatch
):
    tracing, exporter = traced_app
    captured = {}

    def handler(request):
        captured.update(request.headers)
        return httpx.Response(
            200,
            text='data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: [DONE]\n\n',
        )

    backend = OpenAICompatibleBackend(
        "http://model/v1",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        tracing=tracing,
    )
    monkeypatch.setattr(main, "inference_backend", backend)
    response = TestClient(main.app).post(
        "/v1/inference", json={"prompt": "private prompt", "model_name": "demo"}
    )
    assert response.status_code == 200
    span = next(
        span for span in exporter.get_finished_spans() if span.name == "inference"
    )
    assert captured["traceparent"].split("-")[1] == f"{span.context.trace_id:032x}"
    assert captured["traceparent"].split("-")[2] == f"{span.context.span_id:016x}"


def test_incoming_trace_context_is_continued(traced_app):
    _, exporter = traced_app
    trace_id = "1234567890abcdef1234567890abcdef"
    parent_id = "1234567890abcdef"
    response = TestClient(main.app).get(
        "/health", headers={"traceparent": f"00-{trace_id}-{parent_id}-01"}
    )
    assert response.status_code == 200
    span = exporter.get_finished_spans()[0]
    assert f"{span.context.trace_id:032x}" == trace_id
    assert f"{span.parent.span_id:016x}" == parent_id


def test_otlp_http_export_reaches_receiver(monkeypatch):
    pytest.importorskip("opentelemetry.exporter.otlp.proto.http.trace_exporter")
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
        ExportTraceServiceRequest,
    )

    received = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            received.append((self.path, body))
            self.send_response(200)
            self.end_headers()

        def log_message(self, format, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Receiver)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    monkeypatch.setenv(
        "YIELDOPS_OTLP_TRACES_ENDPOINT",
        f"http://127.0.0.1:{server.server_port}/v1/traces",
    )
    tracing = Tracing.from_environment()
    try:
        with tracing.span("export-test", attributes={"yieldops.outcome": "success"}):
            pass
        tracing.close()
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
    assert len(received) == 1 and received[0][0] == "/v1/traces"
    message = ExportTraceServiceRequest.FromString(received[0][1])
    assert message.resource_spans[0].scope_spans[0].spans[0].name == "export-test"
