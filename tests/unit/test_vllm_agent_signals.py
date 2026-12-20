import pytest

from yieldops.agents.vllm_signals import vllm_infrastructure_signals
from yieldops.telemetry.vllm import parse_vllm_metrics


def test_vllm_signals_preserve_units_and_explicit_provenance():
    parsed = parse_vllm_metrics(
        'vllm:num_requests_running{model_name="a"} 2\n'
        'vllm:num_requests_waiting{model_name="a"} 3\n'
        'vllm:kv_cache_usage_perc{model_name="a"} 0.75'
    )
    signals = vllm_infrastructure_signals(
        parsed, labels={"model_name": "a"}, provenance="simulated"
    )
    assert signals.active_requests.value == 2
    assert signals.queue_depth.value == 3
    assert signals.kv_cache_utilization.value == 75
    assert signals.kv_cache_utilization.provenance == "simulated"
    with pytest.raises(ValueError, match="exactly one"):
        vllm_infrastructure_signals(parsed, labels={}, provenance="measured")
