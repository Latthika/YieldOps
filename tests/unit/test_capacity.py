import pytest
from pydantic import ValidationError

from yieldops.forecasting.capacity import CapacityScenario, estimate_capacity


def scenario(**changes):
    return CapacityScenario.model_validate(
        {
            "demand_requests_per_second": [12, 2],
            "interval_seconds": 10,
            "requests_per_second_per_gpu": 5,
            "target_utilization": 0.8,
            "available_gpus": 2,
            "demand_source": "synthetic forecast",
            "service_rate_source": "hypothetical benchmark",
        }
        | changes
    )


def test_capacity_tracks_backlog_and_required_devices():
    result = estimate_capacity(scenario())
    assert result["peak_required_gpus"] == 3
    assert result["intervals"][0]["estimated_end_backlog_requests"] == 20
    assert result["intervals"][1]["estimated_end_backlog_requests"] == 0
    assert result["execution_performed"] is False


def test_capacity_estimates_fifo_queue_delay_and_budget():
    result = estimate_capacity(scenario(queue_delay_budget_seconds=1))
    first, second = result["intervals"]
    assert first["estimated_start_backlog_requests"] == 0
    assert first["estimated_end_queue_delay_seconds"] == 2
    assert first["queue_delay_budget_exceeded"] is True
    assert second["estimated_end_queue_delay_seconds"] == 0
    assert second["queue_delay_budget_exceeded"] is False
    assert result["congested_interval_count"] == 1


def test_capacity_with_no_gpus_has_unbounded_wait_for_backlog():
    result = estimate_capacity(scenario(available_gpus=0, queue_delay_budget_seconds=5))
    assert result["intervals"][0]["estimated_end_queue_delay_seconds"] is None
    assert result["intervals"][0]["queue_delay_unbounded"] is True
    assert result["congested_interval_count"] == 2


def test_capacity_without_budget_leaves_congestion_unknown():
    result = estimate_capacity(scenario())
    assert result["congested_interval_count"] is None
    assert result["intervals"][0]["queue_delay_budget_exceeded"] is None


@pytest.mark.parametrize(
    "changes",
    [
        {"demand_requests_per_second": [-1]},
        {"requests_per_second_per_gpu": 0},
        {"target_utilization": 1.1},
        {"queue_delay_budget_seconds": 0},
    ],
)
def test_rejects_invalid_capacity_inputs(changes):
    with pytest.raises(ValidationError):
        scenario(**changes)
