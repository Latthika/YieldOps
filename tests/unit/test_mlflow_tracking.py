import json

import httpx
import pytest

from yieldops.evaluation.mlflow_tracking import log_routing_report


def test_logs_aggregate_metrics_and_finishes():
    calls = []

    def handle(request):
        body = json.loads(request.content)
        calls.append((request.url.path, body))
        if request.url.path.endswith("/create"):
            return httpx.Response(200, json={"run": {"info": {"run_id": "test-run"}}})
        return httpx.Response(200, json={})

    report = {
        "outcome_provenance": "synthetic",
        "cost_provenance": "estimated_from_supplied_token_rates",
        "task_count": 2,
        "difficulty_threshold": 0.5,
        "policies": {
            "threshold": {
                "accuracy": 1,
                "p95_latency_ms": 10,
                "estimated_cost_per_correct_task_usd": None,
            }
        },
    }
    with httpx.Client(
        base_url="http://localhost", transport=httpx.MockTransport(handle)
    ) as client:
        assert log_routing_report(client, "1", report) == "test-run"
    assert calls[1][0].endswith("/log-batch")
    assert len(calls[1][1]["metrics"]) == 2
    assert calls[2][1]["status"] == "FINISHED"


def test_marks_run_failed_when_logging_fails():
    statuses = []

    def handle(request):
        if request.url.path.endswith("/create"):
            return httpx.Response(200, json={"run": {"info": {"run_id": "test-run"}}})
        if request.url.path.endswith("/log-batch"):
            return httpx.Response(500)
        statuses.append(json.loads(request.content)["status"])
        return httpx.Response(200, json={})

    report = {
        "outcome_provenance": "synthetic",
        "cost_provenance": "estimated",
        "task_count": 1,
        "difficulty_threshold": 0.5,
        "policies": {},
    }
    with httpx.Client(
        base_url="http://localhost", transport=httpx.MockTransport(handle)
    ) as client:
        with pytest.raises(httpx.HTTPStatusError):
            log_routing_report(client, "1", report)
    assert statuses == ["FAILED"]
