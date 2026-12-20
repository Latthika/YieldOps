"""Opt-in PostgreSQL tests. Use a dedicated disposable database."""

import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from yieldops.common.schemas import InferenceRequest
from yieldops.inference.simulator import SimulatedInferenceBackend
from yieldops.telemetry.postgres import PostgresTelemetryStore

DSN = os.environ.get("YIELDOPS_TEST_POSTGRES_DSN")
pytestmark = pytest.mark.skipif(
    not DSN, reason="dedicated PostgreSQL test DSN not configured"
)


def test_postgres_persistence_retention_and_concurrent_writes(monkeypatch):
    import psycopg
    from psycopg import sql

    schema = "yieldops_test_" + uuid4().hex
    with psycopg.connect(DSN, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        # Set the search path in the connection options for this isolated schema.
        from psycopg.conninfo import make_conninfo

        isolated = make_conninfo(DSN, options=f"-c search_path={schema}")
        store = PostgresTelemetryStore(isolated, max_records=3)
        backend = SimulatedInferenceBackend()

        def write(_):
            store.add(backend.infer(InferenceRequest(prompt="fixture")).telemetry)

        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(write, range(8)))
        reopened = PostgresTelemetryStore(isolated, max_records=3)
        assert reopened.summary().request_count == 3
        assert len({item.request_id for item in reopened.snapshot()}) == 3
        from fastapi.testclient import TestClient

        from yieldops.api import main

        monkeypatch.setattr(main, "telemetry_store", reopened)
        with TestClient(main.app) as client:
            assert client.get("/ready").status_code == 200
            response = client.post("/v1/inference", json={"prompt": "fixture"})
            assert response.status_code == 200
            assert client.get("/v1/telemetry/summary").json()["request_count"] == 3
            assert response.json()["request_id"] in {
                str(item.request_id) for item in reopened.snapshot()
            }
    finally:
        with psycopg.connect(DSN, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )
