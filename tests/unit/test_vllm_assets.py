import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_vllm_dashboard_queries_reference_supported_metrics():
    dashboard = json.loads((ROOT / "dashboards/yieldops-vllm.json").read_text())
    queries = [
        target["expr"] for panel in dashboard["panels"] for target in panel["targets"]
    ]
    assert len(queries) == 5
    assert any("vllm:kv_cache_usage_perc" in query for query in queries)
    assert any(
        "vllm:request_time_per_output_token_seconds_bucket" in query
        for query in queries
    )
    assert (
        "job_name: vllm"
        in (ROOT / "monitoring/prometheus.vllm.example.yml").read_text()
    )
