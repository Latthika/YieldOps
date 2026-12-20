"""Optional PostgreSQL telemetry persistence with versioned schema."""

from __future__ import annotations

from yieldops.common.schemas import InferenceTelemetry, TelemetrySummary
from yieldops.telemetry.store import _summarize


class PostgresTelemetryStore:
    """Store bounded request metadata in PostgreSQL transactions."""

    def __init__(self, dsn: str, max_records: int = 10_000) -> None:
        if max_records < 1:
            raise ValueError("max_records must be positive")
        try:
            import psycopg
        except ImportError as exc:
            raise RuntimeError("install the postgres extra to use PostgreSQL") from exc
        self._connect = psycopg.connect
        self._dsn = dsn
        self._max_records = max_records
        with self._connect(self._dsn) as connection:
            connection.execute("SELECT pg_advisory_xact_lock(72403101)")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS yieldops_schema_version "
                "(component TEXT PRIMARY KEY, version INTEGER NOT NULL)"
            )
            row = connection.execute(
                "SELECT version FROM yieldops_schema_version WHERE component = %s",
                ("telemetry",),
            ).fetchone()
            if row and row[0] != 1:
                raise RuntimeError("unsupported PostgreSQL telemetry schema version")
            if not row:
                connection.execute(
                    "CREATE TABLE yieldops_telemetry ("
                    "sequence BIGSERIAL PRIMARY KEY, request_id UUID NOT NULL UNIQUE, "
                    "timestamp_utc TIMESTAMPTZ NOT NULL, payload_json TEXT NOT NULL)"
                )
                connection.execute(
                    "INSERT INTO yieldops_schema_version VALUES (%s, %s)",
                    ("telemetry", 1),
                )

    def add(self, record: InferenceTelemetry) -> None:
        with self._connect(self._dsn) as connection:
            # Serialize retention with inserts across application replicas.
            connection.execute("SELECT pg_advisory_xact_lock(72403102)")
            connection.execute(
                "INSERT INTO yieldops_telemetry(request_id, timestamp_utc, payload_json) "
                "VALUES (%s, %s, %s)",
                (record.request_id, record.timestamp_utc, record.model_dump_json()),
            )
            connection.execute(
                "DELETE FROM yieldops_telemetry WHERE sequence NOT IN "
                "(SELECT sequence FROM yieldops_telemetry ORDER BY sequence DESC LIMIT %s)",
                (self._max_records,),
            )

    def snapshot(self) -> tuple[InferenceTelemetry, ...]:
        with self._connect(self._dsn) as connection:
            rows = connection.execute(
                "SELECT payload_json FROM yieldops_telemetry ORDER BY sequence"
            ).fetchall()
        return tuple(InferenceTelemetry.model_validate_json(row[0]) for row in rows)

    def summary(self) -> TelemetrySummary:
        return _summarize(self.snapshot())

    def ready(self) -> bool:
        """Check the database connection and expected schema version."""
        with self._connect(self._dsn, connect_timeout=2) as connection:
            row = connection.execute(
                "SELECT version FROM yieldops_schema_version WHERE component = %s",
                ("telemetry",),
            ).fetchone()
        return row == (1,)
