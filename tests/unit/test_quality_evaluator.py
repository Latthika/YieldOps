import asyncio

import httpx

from scripts.evaluate_model_quality import evaluate


def test_evaluator_records_served_model_and_observed_provenance(monkeypatch):
    original = httpx.AsyncClient
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "model_name": "model-a",
                "output": "billing",
                "telemetry": {"provenance": "measured"},
            },
        )

    def client_factory(**kwargs):
        return original(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)
    result = asyncio.run(
        evaluate(
            "http://test",
            [{"prompt": "private", "label": "billing"}],
            model_name="model-a",
            concurrency=2,
            temperature=0.2,
            max_output_tokens=32,
            dataset_id="heldout",
            dataset_provenance="representative",
            model_revision="revision-a",
        )
    )
    assert len(requests) == 1
    assert result["quality_metric_provenance"] == "measured"
    assert result["served_models"] == ["model-a"]
    assert result["model_revision"] == "revision-a"
    assert result["request_parameters"]["concurrency"] == 2
    assert result["metrics"]["accuracy"] == 1
    assert "private" not in repr(result)


def test_simulated_backend_cannot_produce_measured_quality(monkeypatch):
    original = httpx.AsyncClient
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "model_name": "demo",
                "output": "billing",
                "telemetry": {"provenance": "simulated"},
            },
        )
    )
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kwargs: original(transport=transport, **kwargs)
    )
    result = asyncio.run(
        evaluate(
            "http://test",
            [{"prompt": "example", "label": "billing"}],
            model_name="demo",
        )
    )
    assert result["quality_metric_provenance"] == "unverified"
