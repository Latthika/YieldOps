import pytest

from yieldops.agents.service import AgentWorkflowService


def test_agent_storage_rejects_conflicting_configuration(monkeypatch):
    monkeypatch.setenv("YIELDOPS_AGENT_POSTGRES_DSN", "postgresql://example")
    monkeypatch.setenv("YIELDOPS_AGENT_CHECKPOINT_DB_PATH", "local.sqlite3")
    with pytest.raises(ValueError, match="only one agent checkpoint store"):
        AgentWorkflowService.from_environment()
