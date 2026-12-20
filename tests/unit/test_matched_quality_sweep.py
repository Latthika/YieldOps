import asyncio

import httpx
import pytest

from scripts.run_matched_quality_sweep import run_sweep


def test_matched_sweep_rejects_simulated_evidence():
    def handler(request):
        return httpx.Response(
            200,
            json={
                "model_name": "model",
                "output": "billing",
                "telemetry": {"provenance": "simulated"},
            },
        )

    async def run():
        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(handler)
        ) as client:
            return await run_sweep(
                client,
                [{"id": "1", "prompt": "test", "label": "billing"}],
                "model",
                1,
                1,
            )

    report = asyncio.run(run())
    assert report["trials"][0]["successful"] == 0
    assert report["trials"][0]["quality"]["correct_count"] == 0


def test_matched_sweep_bounds_concurrency():
    async def run():
        async with httpx.AsyncClient() as client:
            await run_sweep(client, [{"label": "billing"}], "model", 0, 1)

    with pytest.raises(ValueError):
        asyncio.run(run())
