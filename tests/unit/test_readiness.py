from unittest.mock import Mock

from fastapi.testclient import TestClient

from yieldops.api import main
from yieldops.telemetry.postgres import PostgresTelemetryStore


def test_readiness_reports_unavailable_postgres_without_leaking_details(monkeypatch):
    store = Mock(spec=PostgresTelemetryStore)
    store.ready.side_effect = RuntimeError("private connection details")
    monkeypatch.setattr(main, "telemetry_store", store)
    # The readiness route checks the concrete store type.
    with TestClient(main.app) as client:
        response = client.get("/ready")
        assert response.status_code == 503
        assert response.json() == {"detail": "dependency unavailable"}
        assert client.get("/health").status_code == 200


def test_readiness_checks_shared_rate_limit(monkeypatch):
    store = Mock()
    store.ready.side_effect = RuntimeError("private connection details")
    monkeypatch.setattr(main, "rate_limit_store", store)
    with TestClient(main.app) as client:
        response = client.get("/ready")
        assert response.status_code == 503
        assert response.json() == {"detail": "dependency unavailable"}
        assert client.get("/health").status_code == 200


def test_readiness_checks_shared_agent_storage(monkeypatch):
    from yieldops.agents import service

    store = Mock()
    store.ready.return_value = False
    monkeypatch.setenv("YIELDOPS_AGENT_POSTGRES_DSN", "configured")
    monkeypatch.setattr(service, "agent_workflow_service", store)
    client = TestClient(main.app)
    response = client.get("/ready")
    assert response.status_code == 503
    store.ready.assert_called_once()
