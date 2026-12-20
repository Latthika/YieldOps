from yieldops.agents.diagnostics import DiagnosticSeries, rank_hypotheses


def test_ranked_associations_preserve_missing_signals_and_uncertainty():
    series = DiagnosticSeries(
        source="synthetic fixture",
        provenance="simulated",
        windows=[
            {"latency_ms": 10, "queue_depth": 1, "gpu_utilization_percent": 60},
            {"latency_ms": 20, "queue_depth": 2, "gpu_utilization_percent": 60},
            {"latency_ms": 30, "queue_depth": 3, "gpu_utilization_percent": 60},
        ],
    )
    findings = rank_hypotheses(series)
    assert len(findings) == 1
    assert findings[0]["hypothesis"] == "queue_congestion"
    assert findings[0]["pearson_correlation"] == 1
    assert findings[0]["root_cause_confirmed"] is False
    assert findings[0]["provenance"] == "simulated"
