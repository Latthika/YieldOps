"""Bounded memory and persistent SQLite telemetry stores."""

import sqlite3
from math import ceil
from pathlib import Path
from threading import Lock

from yieldops.common.schemas import (
    InferenceTelemetry,
    MetricProvenance,
    TelemetrySummary,
)


class InMemoryTelemetryStore:
    """Keep request metadata in process memory; restart clears this store."""

    def __init__(self, max_records: int = 10_000) -> None:
        if max_records < 1:
            raise ValueError("max_records must be positive")
        self._max_records = max_records
        self._records: list[InferenceTelemetry] = []
        self._lock = Lock()

    def add(self, record: InferenceTelemetry) -> None:
        with self._lock:
            self._records.append(record)
            if len(self._records) > self._max_records:
                del self._records[: len(self._records) - self._max_records]

    def snapshot(self) -> tuple[InferenceTelemetry, ...]:
        """Return a stable copy for profiling and cost analysis."""
        with self._lock:
            return tuple(self._records)

    def summary(self) -> TelemetrySummary:
        with self._lock:
            records = tuple(self._records)

        return _summarize(records)


class SQLiteTelemetryStore:
    """Persist bounded, prompt-free telemetry in a local SQLite database.

    SQLite WAL is intended for a local filesystem shared by processes on one
    host. This store is not a distributed database and is not for network filesystems.
    """

    def __init__(self, database_path: str | Path, max_records: int = 10_000) -> None:
        if max_records < 1:
            raise ValueError("max_records must be positive")
        self._database_path = Path(database_path).expanduser().resolve()
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        self._max_records = max_records
        self._lock = Lock()
        self._connection = sqlite3.connect(
            str(self._database_path), timeout=10, check_same_thread=False
        )
        self._connection.row_factory = sqlite3.Row
        with self._lock:
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA synchronous=FULL")
            schema_version = self._connection.execute("PRAGMA user_version").fetchone()[
                0
            ]
            if schema_version not in (0, 1):
                self._connection.close()
                raise RuntimeError(
                    f"unsupported telemetry database schema version: {schema_version}"
                )
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS telemetry (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT NOT NULL UNIQUE,
                    timestamp_utc TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_telemetry_timestamp
                    ON telemetry(timestamp_utc);
                PRAGMA user_version=1;
                """
            )

    def add(self, record: InferenceTelemetry) -> None:
        payload = record.model_dump_json()
        with self._lock:
            try:
                self._connection.execute("BEGIN IMMEDIATE")
                self._connection.execute(
                    "INSERT INTO telemetry(request_id, timestamp_utc, payload_json) VALUES (?, ?, ?)",
                    (str(record.request_id), record.timestamp_utc.isoformat(), payload),
                )
                self._connection.execute(
                    "DELETE FROM telemetry WHERE sequence NOT IN "
                    "(SELECT sequence FROM telemetry ORDER BY sequence DESC LIMIT ?)",
                    (self._max_records,),
                )
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise

    def snapshot(self) -> tuple[InferenceTelemetry, ...]:
        """Return persisted records oldest-to-newest within the retention window."""
        with self._lock:
            rows = self._connection.execute(
                "SELECT payload_json FROM telemetry ORDER BY sequence ASC"
            ).fetchall()
        return tuple(InferenceTelemetry.model_validate_json(row[0]) for row in rows)

    def summary(self) -> TelemetrySummary:
        return _summarize(self.snapshot())

    def close(self) -> None:
        """Close the database handle; the file and records remain on disk."""
        with self._lock:
            self._connection.close()


def _summarize(records: tuple[InferenceTelemetry, ...]) -> TelemetrySummary:
    latencies = sorted(
        record.end_to_end_latency_ms
        for record in records
        if record.end_to_end_latency_ms is not None
    )
    provenances = {record.provenance for record in records}
    return TelemetrySummary(
        request_count=len(records),
        successful_request_count=sum(record.success for record in records),
        failed_request_count=sum(not record.success for record in records),
        simulated_request_count=sum(
            record.provenance == MetricProvenance.SIMULATED for record in records
        ),
        measured_request_count=sum(
            record.provenance == MetricProvenance.MEASURED for record in records
        ),
        estimated_request_count=sum(
            record.provenance == MetricProvenance.ESTIMATED for record in records
        ),
        requests_without_token_counts=sum(
            record.input_tokens is None or record.output_tokens is None
            for record in records
        ),
        total_input_tokens=sum(record.input_tokens or 0 for record in records),
        total_output_tokens=sum(record.output_tokens or 0 for record in records),
        p50_end_to_end_latency_ms=_nearest_rank(latencies, 0.50),
        p95_end_to_end_latency_ms=_nearest_rank(latencies, 0.95),
        p99_end_to_end_latency_ms=_nearest_rank(latencies, 0.99),
        provenance=next(iter(provenances)) if len(provenances) == 1 else None,
    )


def _nearest_rank(values: list[float], percentile: float) -> float | None:
    """Return the nearest-rank percentile; an empty sample has no percentile."""
    if not values:
        return None
    rank = max(1, ceil(len(values) * percentile))
    return values[rank - 1]
