from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from yieldops.cost.infrastructure import (
    InfrastructureCostStudy,
    estimate_infrastructure_cost,
)


def interval(**changes):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return {
        "gpu_id": "gpu-1",
        "start": start,
        "end": start + timedelta(hours=2),
        "usd_per_gpu_hour": 3,
        "workload_shares": {"a": 0.5, "b": 0.25},
        "rate_source": "hypothetical rate",
        "allocation_source": "fixture shares",
    } | changes


def test_allocation_preserves_unassigned_cost():
    result = estimate_infrastructure_cost(
        InfrastructureCostStudy(intervals=[interval()])
    )
    assert result["billed_gpu_hours"] == 2
    assert result["estimated_total_usd"] == 6
    assert result["estimated_by_workload_usd"] == {"a": 3, "b": 1.5}
    assert result["estimated_unassigned_usd"] == 1.5
    assert result["billing_verified"] is False


@pytest.mark.parametrize(
    "changes",
    [
        {"workload_shares": {"a": 0.8, "b": 0.3}},
        {"usd_per_gpu_hour": -1},
        {"start": datetime(2026, 1, 1)},
        {"end": datetime(2025, 1, 1, tzinfo=timezone.utc)},
    ],
)
def test_invalid_intervals_rejected(changes):
    with pytest.raises(ValidationError):
        InfrastructureCostStudy(intervals=[interval(**changes)])


def test_overlapping_gpu_intervals_rejected_but_distinct_devices_allowed():
    with pytest.raises(ValidationError):
        InfrastructureCostStudy(intervals=[interval(), interval()])
    study = InfrastructureCostStudy(intervals=[interval(), interval(gpu_id="gpu-2")])
    assert estimate_infrastructure_cost(study)["estimated_total_usd"] == 12


def test_idle_and_utilization_use_only_sourced_coverage():
    first = interval(
        idle_fraction=0.25,
        idle_source="scheduler idle records",
        utilization_percent=40,
        utilization_source="device samples",
    )
    second = interval(
        gpu_id="gpu-2",
        end=first["start"] + timedelta(hours=1),
        utilization_percent=100,
        utilization_source="device samples",
    )
    result = estimate_infrastructure_cost(
        InfrastructureCostStudy(intervals=[first, second])
    )
    assert result["estimated_evidenced_idle_usd"] == 1.5
    assert result["evidenced_idle_gpu_hours"] == 0.5
    assert result["idle_evidence_gpu_hours"] == 2
    assert result["time_weighted_utilization_percent"] == 60
    assert result["utilization_evidence_gpu_hours"] == 3
    assert result["estimated_unassigned_usd"] == 0.75
    unknown = estimate_infrastructure_cost(
        InfrastructureCostStudy(intervals=[interval()])
    )
    assert unknown["estimated_evidenced_idle_usd"] is None
    assert unknown["time_weighted_utilization_percent"] is None


@pytest.mark.parametrize(
    "changes",
    [
        {"idle_fraction": 0.1},
        {"idle_source": "source"},
        {"idle_fraction": 0.5, "idle_source": "source"},
        {"utilization_percent": 50},
        {"utilization_percent": 50, "utilization_source": "  "},
        {"utilization_percent": float("nan"), "utilization_source": "source"},
    ],
)
def test_invalid_idle_or_utilization_evidence_rejected(changes):
    with pytest.raises(ValidationError):
        InfrastructureCostStudy(intervals=[interval(**changes)])
