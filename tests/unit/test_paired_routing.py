import asyncio
import json

import httpx
import pytest

from yieldops.evaluation.paired_routing import collect_paired_outcomes


def test_collects_paired_measured_outcomes_without_persisting_text():
    requests = []

    def handle(request):
        body = json.loads(request.content)
        requests.append(body["model_name"])
        return httpx.Response(
            200,
            json={
                "model_name": body["model_name"],
                "output": "billing" if body["model_name"] == "large" else "general",
                "telemetry": {
                    "provenance": "measured",
                    "token_count_provenance": "measured",
                    "success": True,
                    "input_tokens": 20,
                    "output_tokens": 3,
                },
            },
        )

    async def run():
        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(handle)
        ) as client:
            return await collect_paired_outcomes(
                client,
                [{"id": "a", "label": "billing", "prompt": "private example"}],
                {"a": 0.7},
                ("small", "large"),
            )

    tasks = asyncio.run(run())
    assert requests == ["small", "large"]
    assert tasks[0]["outcomes"]["large"]["correct"]
    assert not tasks[0]["outcomes"]["small"]["correct"]
    assert "private example" not in json.dumps(tasks)


def test_refuses_simulated_or_mismatched_model_evidence():
    def handle(request):
        return httpx.Response(
            200,
            json={
                "model_name": "other",
                "output": "billing",
                "telemetry": {"provenance": "simulated", "success": True},
            },
        )

    async def run():
        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(handle)
        ) as client:
            return await collect_paired_outcomes(
                client,
                [{"id": "a", "label": "billing", "prompt": "test"}],
                {"a": 0.5},
                ("small", "large"),
            )

    with pytest.raises(ValueError, match="measured"):
        asyncio.run(run())


def test_routes_each_model_to_its_own_endpoint():
    seen = []

    def handle(request):
        model = json.loads(request.content)["model_name"]
        seen.append((request.url.host, model))
        return httpx.Response(
            200,
            json={
                "model_name": model,
                "output": "billing",
                "telemetry": {
                    "provenance": "measured",
                    "token_count_provenance": "measured",
                    "success": True,
                    "input_tokens": 20,
                    "output_tokens": 2,
                },
            },
        )

    async def run():
        async with (
            httpx.AsyncClient(
                base_url="http://cheap", transport=httpx.MockTransport(handle)
            ) as cheap,
            httpx.AsyncClient(
                base_url="http://strong", transport=httpx.MockTransport(handle)
            ) as strong,
        ):
            return await collect_paired_outcomes(
                cheap,
                [{"id": "a", "label": "billing", "prompt": "test"}],
                {"a": 0.2},
                ("small", "large"),
                model_clients={"small": cheap, "large": strong},
            )

    tasks = asyncio.run(run())
    assert seen == [("cheap", "small"), ("strong", "large")]
    assert all(outcome["correct"] for outcome in tasks[0]["outcomes"].values())


def test_rejects_incomplete_endpoint_mapping():
    async def run():
        async with httpx.AsyncClient() as client:
            return await collect_paired_outcomes(
                client,
                [{"id": "a", "label": "billing", "prompt": "test"}],
                {"a": 0.2},
                ("small", "large"),
                model_clients={"small": client},
            )

    with pytest.raises(ValueError, match="clients"):
        asyncio.run(run())
