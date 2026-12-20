from scripts.run_release_demo import run_demo


def test_release_demo_distinguishes_simulation_and_blocks_unsupported_evidence():
    report = run_demo()
    assert report["inference_telemetry"]["provenance"] == "simulated"
    assert report["workload"]["request_count"] == 1
    assert report["estimated_cost"]["provenance"] == "estimated"
    assert report["blocked"]["policy_status"] == "blocked_no_feasible_candidate"
    assert report["review"]["recommendation"] is not None
    assert report["review"]["policy_status"] == "rejected"
    assert report["review"]["execution_performed"] is False
