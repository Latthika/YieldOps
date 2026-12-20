"""Tests for bounded in-memory telemetry aggregation."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from yieldops.common.schemas import InferenceTelemetry, MetricProvenance, TaskCategory
from yieldops.telemetry.store import InMemoryTelemetryStore, SQLiteTelemetryStore


def _record(latency_ms: float, input_tokens: int = 2) -> InferenceTelemetry:
    return InferenceTelemetry(
        request_id=uuid4(),
        timestamp_utc=datetime.now(timezone.utc),
        model_name="test-model",
        tenant_id=None,
        task_category=TaskCategory.OTHER,
        input_tokens=input_tokens,
        output_tokens=2,
        token_count_provenance=MetricProvenance.SIMULATED,
        ttft_ms=latency_ms - 10,
        tpot_ms=10,
        end_to_end_latency_ms=latency_ms,
        success=True,
        provenance=MetricProvenance.SIMULATED,
    )


def test_summary_uses_nearest_rank_percentiles_and_token_totals() -> None:
    store = InMemoryTelemetryStore()
    for latency in (31.0, 32.0, 33.0):
        store.add(_record(latency))

    result = store.summary()

    assert result.request_count == 3
    assert result.successful_request_count == 3
    assert result.failed_request_count == 0
    assert result.simulated_request_count == 3
    assert result.measured_request_count == 0
    assert result.estimated_request_count == 0
    assert result.requests_without_token_counts == 0
    assert result.total_input_tokens == 6
    assert result.total_output_tokens == 6
    assert result.p50_end_to_end_latency_ms == 32.0
    assert result.p95_end_to_end_latency_ms == 33.0
    assert result.p99_end_to_end_latency_ms == 33.0
    assert result.provenance == MetricProvenance.SIMULATED


def test_summary_is_empty_before_any_requests() -> None:
    result = InMemoryTelemetryStore().summary()

    assert result.request_count == 0
    assert result.p50_end_to_end_latency_ms is None
    assert result.p95_end_to_end_latency_ms is None
    assert result.p99_end_to_end_latency_ms is None


def test_store_rejects_invalid_capacity_and_keeps_only_recent_records() -> None:
    with pytest.raises(ValueError, match="max_records must be positive"):
        InMemoryTelemetryStore(max_records=0)

    store = InMemoryTelemetryStore(max_records=2)
    store.add(_record(10.0))
    store.add(_record(20.0))
    store.add(_record(30.0))

    summary = store.summary()
    assert summary.request_count == 2
    assert summary.p50_end_to_end_latency_ms == 20.0
    assert summary.p95_end_to_end_latency_ms == 30.0


def test_sqlite_store_retains_bounded_records_across_reopen(tmp_path) -> None:
    database = tmp_path / "state" / "telemetry.sqlite3"
    store = SQLiteTelemetryStore(database, max_records=2)
    store.add(_record(10.0))
    store.add(_record(20.0))
    store.add(_record(30.0))
    assert [row.end_to_end_latency_ms for row in store.snapshot()] == [20.0, 30.0]
    store.close()

    reopened = SQLiteTelemetryStore(database, max_records=2)
    assert [row.end_to_end_latency_ms for row in reopened.snapshot()] == [20.0, 30.0]
    assert reopened.summary().request_count == 2
    reopened.close()


def test_sqlite_store_rolls_back_duplicate_request_id(tmp_path) -> None:
    store = SQLiteTelemetryStore(tmp_path / "telemetry.sqlite3")
    record = _record(10.0)
    store.add(record)
    with pytest.raises(sqlite3.IntegrityError):
        store.add(record)
    assert store.summary().request_count == 1
    store.close()


def test_sqlite_store_rejects_invalid_capacity(tmp_path) -> None:
    with pytest.raises(ValueError, match="max_records must be positive"):
        SQLiteTelemetryStore(tmp_path / "telemetry.sqlite3", max_records=0)


def test_two_sqlite_store_instances_serialize_concurrent_writes(tmp_path) -> None:
    database = tmp_path / "shared.sqlite3"
    first = SQLiteTelemetryStore(database)
    second = SQLiteTelemetryStore(database)
    stores = (first, second)
    records = [_record(float(index + 11)) for index in range(20)]

    def write(index: int) -> None:
        stores[index % 2].add(records[index])

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(write, range(len(records))))
    assert first.summary().request_count == 20
    first.close()
    second.close()
