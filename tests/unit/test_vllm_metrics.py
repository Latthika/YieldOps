from pathlib import Path

import pytest

from yieldops.agents.vllm_signals import vllm_infrastructure_signals
from yieldops.telemetry.vllm import parse_vllm_metrics


def test_vllm_gauges_preserve_labels_and_missing_values():
    result = parse_vllm_metrics("""
# TYPE vllm:num_requests_running gauge
vllm:num_requests_running{model_name="model-a",engine="0"} 2
vllm:num_requests_waiting{engine="0",model_name="model-a"} 3
vllm:kv_cache_usage_perc{model_name="model-a",engine="0"} 0.75
vllm:num_requests_running{model_name="model-b"} 1
vllm:kv_cache_usage_perc{model_name="model-b"} NaN
vllm:num_requests_waiting{model_name="model-b"} -1
vllm:kv_cache_usage_perc{model_name="model-c"} 1.5
""")
    assert result["provenance"] == "measured"
    assert result["rejected_samples"] == 3
    assert result["series"][0]["gauges"] == {
        "running_requests": 2,
        "waiting_requests": 3,
        "kv_cache_fraction": 0.75,
    }
    assert result["series"][1]["gauges"] == {"running_requests": 1}


def test_vllm_duplicate_and_missing_series():
    with pytest.raises(ValueError, match="duplicate"):
        parse_vllm_metrics("vllm:num_requests_running 1\nvllm:num_requests_running 2")
    assert parse_vllm_metrics("unrelated 1")["provenance"] == "unavailable"


def test_measured_vllm_0112_capture():
    capture = (
        Path(__file__).resolve().parents[1] / "fixtures/vllm/metrics-sanitized.prom"
    )
    result = parse_vllm_metrics(capture.read_text())
    assert result == {
        "source": "vllm_prometheus",
        "provenance": "measured",
        "series": [
            {
                "labels": {"engine": "0", "model_name": "qwen-staging"},
                "gauges": {
                    "running_requests": 0,
                    "waiting_requests": 0,
                    "kv_cache_fraction": 0,
                },
            }
        ],
        "rejected_samples": 0,
    }
    signals = vllm_infrastructure_signals(
        result, labels=result["series"][0]["labels"], provenance="measured"
    )
    assert signals.kv_cache_utilization.value == 0
    assert signals.kv_cache_utilization.provenance == "measured"
