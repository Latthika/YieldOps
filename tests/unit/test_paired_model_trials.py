import asyncio
import json

import httpx
import pytest

from scripts.run_paired_model_trials import run_paired
from tests.unit.test_task_sweep import EXAMPLES
from yieldops.evaluation.trial_order import paired_trial_order


def test_paired_order_is_reproducible_and_balanced():
    schedule = paired_trial_order(["baseline", "candidate"], 4, 42)
    assert schedule == paired_trial_order(["baseline", "candidate"], 4, 42)
    for index in (0, 4):
        assert [v for v, _ in schedule[index : index + 2]] == [
            v for v, _ in reversed(schedule[index + 2 : index + 4])
        ]
    with pytest.raises(ValueError):
        paired_trial_order(["same", "same"], 1, 42)


def test_paired_runner_excludes_warmup_and_records_sequence():
    calls = []

    def handler(model):
        def respond(request):
            payload = json.loads(request.content)
            calls.append((model, payload["prompt"]))
            return httpx.Response(
                200,
                json={
                    "model_name": model,
                    "output": "7",
                    "telemetry": {"provenance": "measured", "success": True},
                },
            )

        return respond

    async def run():
        async with (
            httpx.AsyncClient(
                base_url="http://a", transport=httpx.MockTransport(handler("a"))
            ) as a,
            httpx.AsyncClient(
                base_url="http://b", transport=httpx.MockTransport(handler("b"))
            ) as b,
        ):
            return await run_paired(
                {"baseline": a, "candidate": b},
                {"baseline": "a", "candidate": "b"},
                EXAMPLES,
                2,
                42,
                1,
            )

    results = asyncio.run(run())
    assert len(calls) == 2 + 2 * 2 * len(EXAMPLES)
    assert calls[0][1] == calls[1][1] == "Reply with the word ready."
    sequences = [t["execution_sequence"] for r in results.values() for t in r["trials"]]
    assert sorted(sequences) == [1, 2, 3, 4]
