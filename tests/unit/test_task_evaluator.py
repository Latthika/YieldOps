import json

import httpx
import pytest

from scripts.evaluate_task_quality import evaluate


def test_evaluates_all_task_types_and_preserves_provenance():
    outputs = iter(['{"item":"pen"}', "The release moved.", "7"])
    examples = [
        {
            "id": "1",
            "task": "structured_extraction",
            "prompt": "extract",
            "reference": {"item": "pen"},
        },
        {
            "id": "2",
            "task": "summarization",
            "prompt": "summarize",
            "reference": "The release moved.",
        },
        {
            "id": "3",
            "task": "question_answering",
            "prompt": "question",
            "reference": "7",
        },
    ]

    def handle(request):
        assert json.loads(request.content)["model_name"] == "test"
        return httpx.Response(
            200,
            json={
                "model_name": "test",
                "output": next(outputs),
                "telemetry": {"provenance": "simulated"},
            },
        )

    with httpx.Client(
        base_url="http://test", transport=httpx.MockTransport(handle)
    ) as client:
        result = evaluate(client, examples, "test")
    assert result["metric_provenance"] == "unverified"
    assert result["tasks"]["structured_extraction"]["mean_metrics"]["field_f1"] == 1
    assert result["tasks"]["question_answering"]["mean_metrics"]["exact_match"] == 1


def test_invalid_reference_rejected_before_requests():
    with httpx.Client(base_url="http://test") as client, pytest.raises(ValueError):
        evaluate(
            client,
            [
                {
                    "id": "1",
                    "task": "structured_extraction",
                    "prompt": "x",
                    "reference": "bad",
                }
            ],
            "test",
        )
