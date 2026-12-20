from fastapi.testclient import TestClient

from yieldops.agents import service as agent_service
from yieldops.agents.service import AgentWorkflowService
from yieldops.api import main
from yieldops.api.main import app
from yieldops.api.security import load_api_access


def test_assessment_api_runs_bounded_simulated_comparison():
    payload = {
        "objective": "maximize_throughput",
        "constraints": {
            "max_p95_latency_ms": 200,
            "min_quality_accuracy": 0.8,
            "max_error_rate": 0.02,
        },
        "candidates": [
            {
                "candidate_id": "fixture",
                "model_name": "fixture",
                "concurrency": 1,
                "p95_latency_ms": 100,
                "p95_latency_provenance": "measured",
                "throughput_requests_per_second": 10,
                "throughput_provenance": "measured",
                "success_rate": 1,
                "reliability_provenance": "measured",
                "quality_accuracy": 0.9,
                "quality_macro_f1": 0.9,
                "quality_sample_count": 20,
                "quality_dataset_id": "fixture",
                "quality_dataset_provenance": "representative",
                "quality_metric_provenance": "measured",
            }
        ],
        "simulated_comparison": {
            "request_count": 3,
            "baseline": {"base_ttft_ms": 40},
            "candidate": {"base_ttft_ms": 10},
        },
    }
    with TestClient(app) as client:
        response = client.post("/v1/agents/optimization/assess", json=payload)
        assert response.status_code == 200, response.text
        result = response.json()
        comparison = result["benchmark_review"]["simulated_comparison"]
        assert comparison["simulated_p95_delta_ms"] == -30
        assert comparison["metric_provenance"] == "simulated"
        assert result["execution_performed"] is False
        payload["simulated_comparison"]["request_count"] = 101
        assert (
            client.post("/v1/agents/optimization/assess", json=payload).status_code
            == 422
        )


def test_assessment_api_approval_flow_and_invalid_token():
    client = TestClient(app)
    payload = {
        "objective": "maximize_throughput",
        "constraints": {
            "max_p95_latency_ms": 200,
            "min_quality_accuracy": 0.8,
            "max_error_rate": 0.02,
        },
        "candidates": [
            {
                "candidate_id": "api-candidate",
                "model_name": "demo",
                "concurrency": 2,
                "p95_latency_ms": 100,
                "p95_latency_provenance": "measured",
                "throughput_requests_per_second": 10,
                "throughput_provenance": "measured",
                "success_rate": 1,
                "reliability_provenance": "measured",
                "quality_accuracy": 0.9,
                "quality_macro_f1": 0.9,
                "quality_sample_count": 20,
                "quality_dataset_id": "heldout",
                "quality_dataset_provenance": "representative",
                "quality_metric_provenance": "measured",
            }
        ],
    }
    assessed = client.post("/v1/agents/optimization/assess", json=payload)
    assert assessed.status_code == 200, assessed.text
    result = assessed.json()
    assert result["status"] == "awaiting_approval"
    assert result["execution_performed"] is False
    invalid = client.post(
        f"/v1/agents/optimization/{result['thread_id']}/approval",
        json={
            "approval_token": "x" * 40,
            "decision": {"approved": True, "reviewer": "test"},
        },
    )
    assert invalid.status_code == 404
    completed = client.post(
        f"/v1/agents/optimization/{result['thread_id']}/approval",
        json={
            "approval_token": result["approval_token"],
            "decision": {"approved": True, "reviewer": "test"},
        },
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["policy_status"] == "approved_for_future_execution"
    assert completed.json()["execution_performed"] is False


def test_api_can_resume_durable_approval_after_service_restart(tmp_path, monkeypatch):
    database_path = str(tmp_path / "api-agent-state.sqlite3")
    first_service = AgentWorkflowService(database_path)
    monkeypatch.setattr(agent_service, "agent_workflow_service", first_service)
    payload = {
        "objective": "maximize_throughput",
        "constraints": {
            "max_p95_latency_ms": 200,
            "min_quality_accuracy": 0.8,
            "max_error_rate": 0.02,
        },
        "candidates": [
            {
                "candidate_id": "restart-candidate",
                "model_name": "demo",
                "concurrency": 2,
                "p95_latency_ms": 100,
                "p95_latency_provenance": "measured",
                "throughput_requests_per_second": 10,
                "throughput_provenance": "measured",
                "success_rate": 1,
                "reliability_provenance": "measured",
                "quality_accuracy": 0.9,
                "quality_macro_f1": 0.9,
                "quality_sample_count": 20,
                "quality_dataset_id": "heldout",
                "quality_dataset_provenance": "representative",
                "quality_metric_provenance": "measured",
            }
        ],
    }
    with TestClient(app) as client:
        started = client.post("/v1/agents/optimization/assess", json=payload).json()
        assert started["status"] == "awaiting_approval"
        first_service.close()
        restarted_service = AgentWorkflowService(database_path)
        monkeypatch.setattr(agent_service, "agent_workflow_service", restarted_service)
        completed = client.post(
            f"/v1/agents/optimization/{started['thread_id']}/approval",
            json={
                "approval_token": started["approval_token"],
                "decision": {"approved": True, "reviewer": "api-restart-test"},
            },
        )
        replayed = client.post(
            f"/v1/agents/optimization/{started['thread_id']}/approval",
            json={
                "approval_token": started["approval_token"],
                "decision": {"approved": True, "reviewer": "api-restart-test"},
            },
        )
        changed_decision = client.post(
            f"/v1/agents/optimization/{started['thread_id']}/approval",
            json={
                "approval_token": started["approval_token"],
                "decision": {"approved": False, "reviewer": "api-restart-test"},
            },
        )
    assert completed.status_code == 200, completed.text
    assert completed.json()["policy_status"] == "approved_for_future_execution"
    assert completed.json()["execution_performed"] is False
    assert replayed.status_code == 200 and replayed.json() == completed.json()
    assert changed_decision.status_code == 404
    restarted_service.close()


def test_approval_requires_reviewer_role_and_matching_identity(monkeypatch):
    import json

    policy = load_api_access(
        {
            "YIELDOPS_API_KEYS_JSON": json.dumps(
                [
                    {"subject": "reviewer-a", "token": "a" * 40, "roles": ["reviewer"]},
                    {"subject": "optimizer", "token": "b" * 40, "roles": ["optimizer"]},
                ]
            )
        }
    )
    monkeypatch.setattr(main, "api_access", policy)
    client = TestClient(app)
    payload = {
        "approval_token": "x" * 40,
        "decision": {"approved": True, "reviewer": "someone-else"},
    }
    path = "/v1/agents/optimization/example/approval"
    assert client.post(path, json=payload).status_code == 401
    assert (
        client.post(
            path, json=payload, headers={"Authorization": "Bearer " + "b" * 40}
        ).status_code
        == 403
    )
    assert (
        client.post(
            path, json=payload, headers={"Authorization": "Bearer " + "a" * 40}
        ).status_code
        == 403
    )
    payload["decision"]["reviewer"] = "reviewer-a"
    assert (
        client.post(
            path, json=payload, headers={"Authorization": "Bearer " + "a" * 40}
        ).status_code
        == 404
    )
