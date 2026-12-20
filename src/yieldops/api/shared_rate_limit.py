"""PostgreSQL-backed fixed-window request budgets."""

import hashlib


class PostgresRateLimitStore:
    """Coordinate direct-client request counts using database time."""

    def __init__(self, dsn: str) -> None:
        import psycopg

        self._connect = psycopg.connect
        self._dsn = dsn
        with self._connect(dsn) as connection:
            connection.execute("SELECT pg_advisory_xact_lock(72403104)")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS yieldops_rate_windows ("
                "client_hash TEXT PRIMARY KEY, window_start BIGINT NOT NULL, "
                "request_count BIGINT NOT NULL, expires_at BIGINT NOT NULL)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS yieldops_rate_windows_expiry "
                "ON yieldops_rate_windows(expires_at)"
            )

    def ready(self) -> bool:
        """Check the shared budget table without consuming a request."""
        with self._connect(self._dsn, connect_timeout=2) as connection:
            connection.execute("SELECT client_hash FROM yieldops_rate_windows LIMIT 0")
        return True

    def consume(self, client: str, limit: int, window: int) -> tuple[bool, int]:
        if limit < 1 or window < 1:
            raise ValueError("limit and window must be positive")
        digest = hashlib.sha256(client.encode()).hexdigest()
        with self._connect(self._dsn) as connection:
            now = int(
                connection.execute(
                    "SELECT floor(extract(epoch FROM statement_timestamp()))::bigint"
                ).fetchone()[0]
            )
            start = now - now % window
            # Expired addresses no longer affect the current budget.
            connection.execute(
                "DELETE FROM yieldops_rate_windows WHERE expires_at <= %s", (now,)
            )
            row = connection.execute(
                "INSERT INTO yieldops_rate_windows "
                "(client_hash, window_start, request_count, expires_at) "
                "VALUES (%s, %s, 1, %s) "
                "ON CONFLICT (client_hash) DO UPDATE SET "
                "request_count = CASE WHEN yieldops_rate_windows.window_start = "
                "EXCLUDED.window_start THEN yieldops_rate_windows.request_count + 1 "
                "ELSE 1 END, window_start = EXCLUDED.window_start, "
                "expires_at = EXCLUDED.expires_at RETURNING request_count",
                (digest, start, start + window),
            ).fetchone()
        return row[0] <= limit, max(1, start + window - now)
