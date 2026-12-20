from scripts.run_inprocess_benchmark import run
from yieldops.api import main as api


def test_benchmark_preserves_application_state_and_labels_simulation():
    original = (api.telemetry_store, api.prometheus_metrics, api.inference_backend)
    result = run(requests=2, repetitions=1)
    assert (
        api.telemetry_store,
        api.prometheus_metrics,
        api.inference_backend,
    ) == original
    trial = result["trials"][0]
    assert trial["successful"] == 2
    assert trial["backend_inference_latency_ms"]["provenance"] == "simulated"
    assert trial["client_testclient_latency_ms"]["provenance"] == "measured"
