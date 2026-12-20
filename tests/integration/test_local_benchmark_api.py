from fastapi.testclient import TestClient

from yieldops.api.main import app


def test_assessment_local_benchmark_is_opt_in(monkeypatch):
    monkeypatch.delenv("YIELDOPS_BENCHMARK_BASE_URL", raising=False)
    monkeypatch.delenv("YIELDOPS_BENCHMARK_MODEL", raising=False)
    payload = {
        "objective": "maximize_throughput",
        "constraints": {
            "max_p95_latency_ms": 200,
            "min_quality_accuracy": 0.8,
            "max_error_rate": 0.02,
            "allow_synthetic_quality_evidence": True,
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
                "quality_dataset_provenance": "synthetic",
                "quality_metric_provenance": "measured",
            }
        ],
        "local_benchmark": {"repetitions": 1, "concurrency": 1},
    }
    with TestClient(app) as client:
        response = client.post("/v1/agents/optimization/assess", json=payload)
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["benchmark_review"]["local_benchmark"]["status"] == "rejected"
        assert result["benchmark_review"]["verified"] is False
        assert result["policy_status"] == "blocked_evidence_review_failed"
        assert result["execution_performed"] is False
