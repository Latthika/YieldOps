"""Exercise API streaming and JSON with a mocked provider."""

import json

import httpx
from fastapi.testclient import TestClient

from yieldops.api import main
from yieldops.inference.anthropic import AnthropicBackend
from yieldops.telemetry.prometheus import PrometheusMetrics
from yieldops.telemetry.store import SQLiteTelemetryStore

MODEL = "claude-haiku-4-5-20251001"


def stream_body():
    events = [
        {
            "type": "message_start",
            "message": {"model": MODEL, "usage": {"input_tokens": 12}},
        },
        {
            "type": "content_block_delta",
            "delta": {"type": "text_delta", "text": "hello"},
        },
        {
            "type": "message_delta",
            "delta": {"stop_reason": "end_turn"},
            "usage": {"output_tokens": 4},
        },
        {"type": "message_stop"},
    ]
    return "".join("data: " + json.dumps(event) + "\n\n" for event in events)


def test_stream_persists_experiment_and_metrics(monkeypatch, tmp_path):
    provider = AnthropicBackend(
        "test-key",
        MODEL,
        1,
        client=httpx.Client(
            transport=httpx.MockTransport(
                lambda _: httpx.Response(200, text=stream_body())
            )
        ),
    )
    store = SQLiteTelemetryStore(tmp_path / "telemetry.sqlite3")
    monkeypatch.setattr(main, "inference_backend", provider)
    monkeypatch.setattr(main, "telemetry_store", store)
    monkeypatch.setattr(main, "prometheus_metrics", PrometheusMetrics())
    with TestClient(main.app) as client:
        response = client.post(
            "/v1/inference/stream",
            json={"prompt": "private", "experiment_id": "incident-test"},
        )
        assert response.status_code == 200
        assert '"type": "text"' in response.text
        assert '"type": "complete"' in response.text
        assert (
            client.get(
                "/v1/telemetry/summary", params={"experiment_id": "incident-test"}
            ).json()["request_count"]
            == 1
        )
        assert (
            client.get(
                "/v1/telemetry/summary", params={"experiment_id": "other"}
            ).json()["request_count"]
            == 0
        )
        metrics = client.get("/metrics").text
        assert (
            'yieldops_inference_tokens_total{provenance="measured",direction="input"} 12'
            in metrics
        )
        assert "yieldops_inference_estimated_cost_usd_total" in metrics
    assert store.snapshot()[0].experiment_id == "incident-test"
    store.close()


def test_stream_error_is_sanitized(monkeypatch):
    provider = AnthropicBackend(
        "test-key",
        MODEL,
        1,
        client=httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(401, text="secret"))
        ),
    )
    monkeypatch.setattr(main, "inference_backend", provider)
    with TestClient(main.app) as client:
        response = client.post("/v1/inference/stream", json={"prompt": "private"})
    assert '"error": "authentication"' in response.text
    assert "secret" not in response.text
