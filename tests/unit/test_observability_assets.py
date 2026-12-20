import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_grafana_dashboard_queries_exported_inference_metrics():
    dashboard = json.loads((ROOT / "dashboards/yieldops-inference.json").read_text())
    panels = dashboard["panels"]
    expressions = [target["expr"] for panel in panels for target in panel["targets"]]

    assert dashboard["uid"] == "yieldops-inference"
    assert len(panels) == 3
    assert any("yieldops_inference_requests_total" in expr for expr in expressions)
    assert any(
        "yieldops_inference_latency_seconds_bucket" in expr for expr in expressions
    )
    assert any('outcome="failure"' in expr for expr in expressions)


def test_prometheus_scrape_targets_api_and_uses_compose_secret():
    config = (ROOT / "monitoring/prometheus.yml").read_text()
    compose = (ROOT / "compose.yaml").read_text()

    assert "job_name: yieldops-api" in config
    assert 'targets: ["yieldops-api:8000"]' in config
    assert "metrics_path: /metrics" in config
    assert "credentials_file: /run/secrets/yieldops_api_key" in config
    assert "prom/prometheus:v3.17.0" in compose
    assert "grafana/grafana:13.4.0" in compose
    assert "profiles: [observability]" in compose
    assert "environment: YIELDOPS_METRICS_API_KEY" in compose
    assert "environment: GRAFANA_ADMIN_PASSWORD" in compose
