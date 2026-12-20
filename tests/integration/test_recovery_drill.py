from scripts.run_recovery_drill import run_drill


def test_application_recovers_telemetry_and_paused_approval():
    assert run_drill() == {
        "telemetry_requests": 1,
        "restored_approval": "rejected",
        "execution_performed": False,
    }
