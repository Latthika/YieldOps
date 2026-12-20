import asyncio
import json

import httpx
import pytest

from scripts.run_task_quality_sweep import (
    evidence_provenance,
    resolve_dataset_provenance,
    sweep,
    warmup_model,
)
from yieldops.evaluation.task_sweep import (
    format_prompt,
    run_task_trial,
    validate_examples,
)

EXAMPLES = [
    {
        "id": "a",
        "task": "structured_extraction",
        "prompt": "extract",
        "reference": {"x": 1},
    },
    {"id": "b", "task": "question_answering", "prompt": "answer", "reference": "7"},
    {
        "id": "c",
        "task": "summarization",
        "prompt": "summarize",
        "reference": "blue sky",
    },
]


def test_matched_trials_score_and_estimate_cost():
    def handle(request):
        payload = json.loads(request.content)
        assert payload["temperature"] == 0
        outputs = {"extract": '{"x":1}', "answer": "7", "summarize": "blue sky"}
        return httpx.Response(
            200,
            json={
                "model_name": "test",
                "output": outputs[payload["prompt"]],
                "telemetry": {"provenance": "measured", "success": True},
            },
        )

    async def run():
        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(handle)
        ) as client:
            return await sweep(client, EXAMPLES, "test", [1, 2], 2, 0.7, 3600)

    results = asyncio.run(run())
    assert len(results) == 2
    for level in results:
        assert len(level["trials"]) == 2
        for trial in level["trials"]:
            assert trial["correct_tasks"] == trial["successful_requests"] == 3
            assert trial["estimated_cost_per_correct_task_usd"] == pytest.approx(
                trial["elapsed_seconds"] / 3
            )


def test_failed_or_simulated_responses_do_not_count_as_correct():
    async def run():
        transport = httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "model_name": "test",
                    "output": "7",
                    "telemetry": {"provenance": "simulated", "success": True},
                },
            )
        )
        async with httpx.AsyncClient(
            base_url="http://test", transport=transport
        ) as client:
            return await run_task_trial(client, EXAMPLES, "test", 2, 0.7)

    trial = asyncio.run(run())
    assert trial["correct_tasks"] == trial["successful_requests"] == 0
    assert sum(task["failed"] for task in trial["tasks"].values()) == 3


@pytest.mark.parametrize(
    "examples", [[], [EXAMPLES[0], EXAMPLES[0]], [{"id": "x", "task": []}]]
)
def test_invalid_examples_rejected(examples):
    with pytest.raises(ValueError):
        validate_examples(examples)


def test_nonfinite_rate_rejected():
    with pytest.raises(ValueError):
        asyncio.run(sweep(None, EXAMPLES, "test", [1], 1, 0.7, float("nan")))


def test_prompt_format_never_includes_reference():
    item = {
        "task": "question_answering",
        "prompt": "How many?",
        "reference": "secret answer",
    }
    assert format_prompt(item, "direct") == "How many?"
    instructed = format_prompt(item, "task_instructions")
    assert "How many?" in instructed
    assert "secret answer" not in instructed
    with pytest.raises(ValueError):
        format_prompt(item, "unknown")


def test_report_provenance_requires_verified_model_responses():
    results = [{"trials": [{"requests": 3, "successful_requests": 0}]}]
    assert evidence_provenance(results) == {
        "performance_provenance": "unknown",
        "quality_metric_provenance": "unknown",
        "attempted_requests": 3,
        "verified_model_responses": 0,
    }
    results[0]["trials"].append({"requests": 3, "successful_requests": 2})
    assert evidence_provenance(results)["performance_provenance"] == "measured"
    assert evidence_provenance(results)["verified_model_responses"] == 2


def test_report_provenance_rejects_inconsistent_counts():
    with pytest.raises(ValueError, match="inconsistent"):
        evidence_provenance([{"trials": [{"requests": 1, "successful_requests": 2}]}])


def test_custom_dataset_requires_source_for_representative_claim():
    assert resolve_dataset_provenance(True, None, None)[0] == "synthetic"
    assert resolve_dataset_provenance(False, None, None) == ("unknown", None)
    with pytest.raises(ValueError, match="synthetic"):
        resolve_dataset_provenance(True, "representative", "source")
    with pytest.raises(ValueError, match="source"):
        resolve_dataset_provenance(False, "representative", None)
    assert resolve_dataset_provenance(False, "representative", "review-123") == (
        "representative",
        "review-123",
    )


def test_warmup_checks_model_and_provenance():
    async def run(provenance):
        transport = httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "model_name": "test",
                    "telemetry": {"provenance": provenance, "success": True},
                },
            )
        )
        async with httpx.AsyncClient(
            base_url="http://test", transport=transport
        ) as client:
            return await warmup_model(client, "test", 2)

    assert asyncio.run(run("measured")) == 2
    with pytest.raises(ValueError, match="warmup"):
        asyncio.run(run("simulated"))


def test_interleaved_sweep_records_reproducible_trial_order():
    async def run():
        def handle(request):
            return httpx.Response(
                200,
                json={
                    "model_name": "test",
                    "output": "7",
                    "telemetry": {"provenance": "measured", "success": True},
                },
            )

        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(handle)
        ) as client:
            return await sweep(
                client,
                EXAMPLES,
                "test",
                [1, 2, 4],
                3,
                0.7,
                None,
                trial_order="interleaved",
                order_seed=42,
            )

    first, second = asyncio.run(run()), asyncio.run(run())

    def order(results):
        return sorted(
            (trial["execution_sequence"], level["concurrency"], trial["repetition"])
            for level in results
            for trial in level["trials"]
        )

    assert order(first) == order(second)
    for start in (0, 3, 6):
        assert {row[1] for row in order(first)[start : start + 3]} == {1, 2, 4}


def test_unknown_trial_order_rejected():
    with pytest.raises(ValueError, match="order"):
        asyncio.run(sweep(None, EXAMPLES, "test", [1], 1, 0.7, None, trial_order="bad"))
