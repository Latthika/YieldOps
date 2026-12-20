from fastapi.testclient import TestClient

from yieldops.api.main import app


def test_infrastructure_cost_endpoint():
    client = TestClient(app)
    response = client.post(
        "/v1/telemetry/infrastructure-cost-estimate",
        json={
            "intervals": [
                {
                    "gpu_id": "fixture-gpu",
                    "start": "2026-01-01T00:00:00Z",
                    "end": "2026-01-01T01:00:00Z",
                    "usd_per_gpu_hour": 2,
                    "workload_shares": {"demo": 0.75},
                    "rate_source": "hypothetical",
                    "allocation_source": "fixture",
                }
            ]
        },
    )
    assert response.status_code == 200
    assert response.json()["estimated_by_workload_usd"] == {"demo": 1.5}
    assert response.json()["estimated_unassigned_usd"] == 0.5


def test_capacity_estimate_endpoint():
    response = TestClient(app).post(
        "/v1/forecast/capacity-estimate",
        json={
            "demand_requests_per_second": [12, 2],
            "interval_seconds": 10,
            "requests_per_second_per_gpu": 5,
            "target_utilization": 0.8,
            "available_gpus": 2,
            "queue_delay_budget_seconds": 1,
            "demand_source": "synthetic",
            "service_rate_source": "hypothetical",
        },
    )
    assert response.status_code == 200
    assert response.json()["peak_required_gpus"] == 3
    assert response.json()["peak_end_backlog_requests"] == 20
    assert response.json()["congested_interval_count"] == 1
    assert response.json()["intervals"][0]["estimated_end_queue_delay_seconds"] == 2
