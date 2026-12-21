"""Offline contract tests for native Claude Messages."""

import json

import httpx
import pytest

from yieldops.common.schemas import InferenceRequest
from yieldops.inference.anthropic import AnthropicBackend, SpendingLimit
from yieldops.inference.errors import InferenceBackendError

MODEL = "claude-haiku-4-5-20251001"


def events(*items):
    return "".join("data: " + json.dumps(item) + "\n\n" for item in items)


def stream_body(reason="end_turn"):
    return events(
        {
            "type": "message_start",
            "message": {
                "model": MODEL,
                "usage": {"input_tokens": 12, "output_tokens": 1},
            },
        },
        {
            "type": "content_block_delta",
            "delta": {"type": "text_delta", "text": "hello "},
        },
        {
            "type": "content_block_delta",
            "delta": {"type": "text_delta", "text": "world"},
        },
        {
            "type": "message_delta",
            "delta": {"stop_reason": reason},
            "usage": {"output_tokens": 4},
        },
        {"type": "message_stop"},
    )


def backend(handler, cap=1):
    return AnthropicBackend(
        "test-key",
        MODEL,
        cap,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


@pytest.mark.parametrize("stream", [True, False])
def test_usage_and_provenance(stream):
    def handler(request):
        body = json.loads(request.content)
        assert body["stream"] is stream
        assert body["model"] == MODEL
        assert request.headers["x-api-key"] == "test-key"
        if stream:
            return httpx.Response(200, text=stream_body())
        return httpx.Response(
            200,
            json={
                "model": MODEL,
                "usage": {"input_tokens": 12, "output_tokens": 4},
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": "hello world"}],
            },
        )

    result = backend(handler).infer(
        InferenceRequest(prompt="private", stream=stream, experiment_id="incident-1")
    )
    t = result.telemetry
    assert result.output == "hello world"
    assert (t.input_tokens, t.output_tokens, t.experiment_id, t.provider) == (
        12,
        4,
        "incident-1",
        "anthropic",
    )
    assert t.estimated_cost_usd == pytest.approx(0.000032)
    assert (t.ttft_ms is not None) is stream
    assert t.provenance == "measured"
    assert "private" not in t.model_dump_json()


@pytest.mark.parametrize(
    ("status", "category"),
    [
        (401, "authentication"),
        (403, "authentication"),
        (400, "invalid_request"),
        (503, "provider_unavailable"),
        (429, "rate_limited"),
    ],
)
def test_sanitized_errors(status, category):
    b = backend(lambda _: httpx.Response(status, text="secret backend message"))
    with pytest.raises(InferenceBackendError) as exc:
        b.infer(InferenceRequest(prompt="private"))
    assert exc.value.telemetry.error_type == category
    assert "secret" not in exc.value.telemetry.model_dump_json()


@pytest.mark.parametrize(
    ("body", "category"),
    [
        ("data: {broken\n\n", "malformed_response"),
        (
            events(
                {
                    "type": "message_start",
                    "message": {"model": MODEL, "usage": {"input_tokens": 2}},
                }
            ),
            "truncated_stream",
        ),
        (stream_body("max_tokens"), "output_truncated"),
        (
            events({"type": "error", "error": {"message": "secret"}}),
            "provider_stream_error",
        ),
    ],
)
def test_stream_failures(body, category):
    b = backend(lambda _: httpx.Response(200, text=body))
    with pytest.raises(InferenceBackendError) as exc:
        b.infer(InferenceRequest(prompt="private"))
    assert exc.value.telemetry.error_type == category


def test_retry_and_budget(monkeypatch):
    monkeypatch.setattr("yieldops.inference.anthropic.time.sleep", lambda _: None)
    calls = []

    def handler(_):
        calls.append(1)
        return (
            httpx.Response(429)
            if len(calls) == 1
            else httpx.Response(200, text=stream_body())
        )

    b = backend(handler)
    assert b.infer(InferenceRequest(prompt="hello")).telemetry.success
    assert len(calls) == 2
    limited = backend(lambda _: pytest.fail("must not call provider"), cap=0.000001)
    with pytest.raises(InferenceBackendError) as exc:
        limited.infer(InferenceRequest(prompt="hello"))
    assert exc.value.telemetry.error_type == "spending_limit"
    budget = SpendingLimit(1)
    assert budget.reserve(0.75)
    assert not budget.reserve(0.3)
    budget.settle(0.75, 0.1)
    assert budget.reserve(0.8)


def test_timeout_retains_reservation():
    calls = []

    def timeout(request):
        calls.append(1)
        raise httpx.ReadTimeout("secret", request=request)

    b = backend(timeout, cap=0.0012)
    with pytest.raises(InferenceBackendError) as exc:
        b.infer(InferenceRequest(prompt="hello"))
    assert exc.value.telemetry.error_type == "timeout"
    with pytest.raises(InferenceBackendError) as exc:
        b.infer(InferenceRequest(prompt="hello"))
    assert exc.value.telemetry.error_type == "spending_limit"
    assert len(calls) == 1


def test_model_mismatch_and_cached_usage_are_rejected():
    for message, category in [
        ({"model": "other", "usage": {"input_tokens": 1}}, "model_mismatch"),
        (
            {
                "model": MODEL,
                "usage": {"input_tokens": 1, "cache_read_input_tokens": 3},
            },
            "unsupported_cached_usage",
        ),
    ]:
        body = events({"type": "message_start", "message": message})
        b = backend(lambda _: httpx.Response(200, text=body))
        with pytest.raises(InferenceBackendError) as exc:
            b.infer(InferenceRequest(prompt="hello"))
        assert exc.value.telemetry.error_type == category


def test_benchmark_requires_approval(monkeypatch):
    from scripts.benchmark_anthropic import main

    monkeypatch.setattr(
        "sys.argv", ["benchmark", "--model", MODEL, "--cap-usd", "0.05"]
    )
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2


def test_benchmark_validates_structured_response(tmp_path):
    from scripts.benchmark_anthropic import run_one
    from yieldops.telemetry.prometheus import PrometheusMetrics
    from yieldops.telemetry.store import SQLiteTelemetryStore

    def handler(request):
        body = json.loads(request.content)
        schema = body["output_config"]["format"]
        assert schema["type"] == "json_schema"
        assert schema["schema"]["additionalProperties"] is False
        assert schema["schema"]["properties"]["status"]["const"] == "ready"
        if body["stream"]:
            return httpx.Response(
                200,
                text=events(
                    {
                        "type": "message_start",
                        "message": {"model": MODEL, "usage": {"input_tokens": 12}},
                    },
                    {
                        "type": "content_block_start",
                        "content_block": {"type": "text", "text": ""},
                    },
                    {
                        "type": "content_block_delta",
                        "delta": {"type": "text_delta", "text": '{"status":'},
                    },
                    {
                        "type": "content_block_delta",
                        "delta": {"type": "text_delta", "text": '"ready"}'},
                    },
                    {
                        "type": "message_delta",
                        "delta": {"stop_reason": "end_turn"},
                        "usage": {"output_tokens": 4},
                    },
                    {"type": "message_stop"},
                ),
            )
        return httpx.Response(
            200,
            json={
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "model": MODEL,
                "usage": {"input_tokens": 12, "output_tokens": 4},
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": '{"status":"ready"}'}],
            },
        )

    store = SQLiteTelemetryStore(tmp_path / "telemetry.sqlite3")
    metrics = PrometheusMetrics()
    try:
        for stream in (False, True):
            result = run_one(backend(handler), store, metrics, stream=stream)
            assert result["validated"]
            assert result["checks"]["persistence"] and result["checks"]["prometheus"]
            assert all(result["prometheus_checks"].values())
            assert (result["telemetry"]["ttft_ms"] is not None) is stream
        assert len(store.snapshot()) == 2
        assert (
            'yieldops_inference_requests_total{provenance="measured",outcome="success"} 2'
            in metrics.render()
        )
    finally:
        store.close()
